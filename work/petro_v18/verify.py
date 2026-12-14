from build import *
from pathlib import Path
import json

def read(path):
    tree=E.parse(path)
    elements={int(e.get('instanceId')):e for e in tree.findall('./ship/part')}
    assert len(elements)==len(tree.findall('./ship/part'))
    return tree,elements

def seam(a,b):
    qa=a[a[:,1]>7][:,[0,2]]
    qb=b[b[:,1]>7][:,[0,2]]
    delta=np.linalg.norm(qa[:,None]-qb[None,:],axis=2)
    nearest=np.min(delta,axis=1)
    return np.sort(nearest)[1]

before,pre=read(inp)
after,post=read(OUTPUT)
removed=set(pre)-set(post)
assert removed==set(FRAGMENTS[1:])
assert set(post)<=set(pre)
changed={i for i in post if E.tostring(post[i])!=E.tostring(pre[i])}
assert changed==set(OLD)-removed
assert before.find('ship').attrib==after.find('ship').attrib
for a,b in zip(before.findall('./ship/partGroups/group'),after.findall('./ship/partGroups/group'),strict=True):
    ids=[int(i) for i in a.get('ids').split(',')]
    expected=[i for i in ids if i not in removed]
    assert expected==[int(i) for i in b.get('ids').split(',')]
    assert set(expected)<=post.keys()
    assert a.get('name')==b.get('name') and a.get('primary')==b.get('primary')
for gun,ids in RINGS.items():
    ids=[i for i in ids if i in post]
    volumes=[]
    max_gap=0.
    for i in ids:
        v,f=ng.mesh(post[i])
        w,g=ng.mesh(pre[i])
        assert max(abs(v[:,1].min()-w[:,1].min()+.25),abs(v[:,1].max()-w[:,1].max()))<1e-7
        if i!=16195:
            assert np.allclose(v[:,[0,2]],w[:,[0,2]],atol=2e-8,rtol=0)
            assert np.allclose(v[v[:,1]>7],w[w[:,1]>7],atol=2e-8,rtol=0)
        assert ng.convex_error(v,f)<4e-5
        assert ng.volume(v,f)>0
        # Slabs around the mount have their bottoms at Y=6.2755.
        assert v[:,1].min()<6.2755-.20
        volumes.append(v)
    for first,second in zip(volumes,volumes[1:]):
        max_gap=max(max_gap,seam(first,second))
    assert max_gap<.00008,(gun,max_gap)
    print('ring',gun,'panels',len(ids),'bottom',np.unique(np.round([v[:,1].min() for v in volumes],4)), 'max seam mm',round(max_gap*1000,4))
print('all six mount records were preserved')

def bridge_check(ps):
    vv=np.concatenate([mesh(i,ps) for i in BRIDGE_BODY])
    return vv.min(0),vv.max(0)
m0,m1=bridge_check(pre),bridge_check(post)
assert np.isclose(m0[0][1],m1[0][1]) and np.isclose(m0[1][1],m1[1][1])
assert abs(m1[1][0]/m0[1][0]-1.02)<1e-8
print('bridge span',np.round(m0[1]-m0[0],4),np.round(m1[1]-m1[0],4))
for i in WINDOWS:
    v,f=ng.mesh(post[i])
    w,g=ng.mesh(pre[i])
    assert len(f)==12 and ng.volume(v,f)>0.001
    assert np.allclose(v, w*[1.02,1.,1.015]+[0,0,13.005*(1-1.015)],atol=1e-7,rtol=0)

# Compare the forward lower cabin at representative section heights
# to the raw source coordinates converted to the game's 15x working scale.
source_path = Path(json.loads((B/'petro_v17_marked/STATE.json').read_text('utf8'))['OBJ']['path'])
reference=json.loads((B/'petro_v17_marked/STATE.json').read_text('utf8'))['OBJ']
assert sha256(source_path.read_bytes()).hexdigest()==reference['sha256']
cache=np.load(B/'petro_funnels_20261116/source.npz')
t=cache['v'][cache['f']]
c=np.load(B/'petro_funnels_20261116/components.npz')
t=t[c['indices'][c['labels']==c['order'][0]]]
q=t[(abs(t[:,:,0]).max(1)<1.7)&(t[:,:,2].min(1)>17.8)&(t[:,:,2].max(1)<18.3)]

def front(triangles,y):
    z=[]
    for a,b,c in triangles:
        for p,r in ((a,b),(b,c),(c,a)):
            if (p[1]-y)*(r[1]-y)<0:
                z.append(p[2]+(r[2]-p[2])*(y-p[1])/(r[1]-p[1]))
    return max(z)
for y in [13.35,13.6,13.85,14.12]:
    ref=front(q,y)
    a=front(mesh(17540,pre)[ng.F],y)
    b=front(mesh(17540,post)[ng.F],y)
    assert abs(ref-b)<abs(ref-a) and abs(ref-b)<.046
    print('bridge section',y,'source, V17, V18',np.round([ref,a,b],5))
print('changed',len(changed),'removed',len(removed),'all other parts unchanged')
