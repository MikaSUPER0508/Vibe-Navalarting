from survey_v32 import N,V,np
from build_v31 import GROUP
from weapons_v32 import STOCK
from rails_v28 import exterior
from collections import defaultdict

RAILS=[
    ('midfront25','midfront11',5.985,6.998,False),
    ('midfront28','midfront12',5.985,6.998,False),
    ('midfront9','midfront2',15.792,16.491,True),
    ('midfront30','midfront31',22.0185,22.3545,True),
    ('midfront17','midfront29',24.1335,24.4785,True),
    ('midback22','midback8',18.5145,18.8535,True),
]

def chain(source,threshold):
    source=V.source(source)
    keys,ix=np.unique(source[:,:,[0,2]].reshape(-1,2).round(5),axis=0,return_inverse=True)
    d=np.linalg.norm(keys[None]-keys[:,None],axis=-1)
    still=set(range(len(keys)))
    labels={}
    pivots=[]
    while still:
        k=still.pop()
        q=[k]
        for i in q:
            extra={j for j in still if d[i,j]<threshold}
            still.difference_update(extra)
            q.extend(extra)
        labels.update({j:len(pivots) for j in q})
        pivots.append(keys[q].mean(0))
    p=np.array(pivots)
    net=defaultdict(set)
    for tri in ix.reshape(-1,3):
        for u,v in zip(tri,np.roll(tri,1)):
            a,b=labels[u],labels[v]
            if a!=b:
                net[a].add(b)
                net[b].add(a)
    return p,net

from build_v29 import element, EMBED
from foundation_v21 import simplify_line

def ordered(p,net):
    terminal=[i for i,v in net.items() if len(v)==1]
    assert len(terminal) in (0,2) and all(len(v)<=2 for v in net.values())
    first=min(terminal or list(net))
    path=[first]
    last=None
    while True:
        nexts=net[path[-1]]-{last}
        if not nexts or (len(path)>2 and first in nexts):
            break
        last=path[-1]
        path.append(min(nexts))
    assert len(path)==len(net)
    if not terminal:path.append(first)
    return p[path]


def supported_nodes(run,move,t,h0,inset):
    angles=np.arange(16)*np.pi/8
    directions=np.c_[np.cos(angles),np.sin(angles)]
    vicinity=np.r_[[[0.,0.]],*(directions*r for r in (.02,.04,.07,.11,.15,.20,.26))]
    disk=np.r_[[[0.,0.]],directions*.029]
    nodes=[]
    for p,v in zip(run,move):
        around=p+v*inset+vicinity
        q=around[:,None]+disk
        high=exterior(q.reshape(-1,2),t,1.).reshape(q.shape[:2])
        passed=np.all(abs(high-h0)<.0001,axis=1)
        assert passed.any(),(p,h0)
        nodes.append(around[np.flatnonzero(passed)[0]])
    return np.array(nodes)

def add_platform_rails(s,platforms):
    result=[]
    for source,base,h0,h1,short in RAILS:
        pts,graph=chain(source,.025)
        run=ordered(pts,graph)
        middle=np.mean(run,axis=0)
        move=middle-run
        move/=np.linalg.norm(move,axis=1,keepdims=True)
        support=next(q['ids'] for q in platforms if q['source']==base)
        t=V.cat(s.parts,support)[:,:,[1,0,2]]
        for inset in (.023,.034,.055,.075):
            q=supported_nodes(run,move,t,h0,inset)
            path=np.c_[q[:,0],np.full(len(q),h0),q[:,1]]
            path=simplify_line(path,.006)
            pending=[]
            for a,b in zip(path,path[1:]):
                p=element(a,b,short,'475461')
                p.find('scale').set('x','0.7')
                native_h=.7 if short else 1.05
                p.find('scale').set('y',N.fmt((h1-h0+EMBED)/native_h,8))
                v=STOCK['v'+p.get('id')]
                low=v[abs(v[:,1])<1e-5]
                scale=np.array([float(p.find('scale').get(k)) for k in 'xyz'])
                origin=np.array([float(p.find('position').get(k)) for k in 'xyz'])
                foot=(low*scale)@N.rotation(p.find('rotation')).T+origin
                support_y=exterior(foot[:,[0,2]],t,1.)
                if not np.allclose(support_y,h0,atol=.0002):
                    break
                pending.append(p)
            if len(pending)==len(path)-1:
                break
        else:
            raise ValueError(('Cannot seat native railing around the platform',source))
        ids=[s.place(p,GROUP,'Native railing follows OBJ '+source) for p in pending]
        result.append({'source':source,'platform':base,'ids':ids,'nodes':path.tolist(),
                       'rail_inset_m':inset,'maximum_height':h1})
        print(source,len(ids),'native rails',inset,flush=True)
    return result




