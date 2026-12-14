from collections import defaultdict, Counter
from copy import deepcopy
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from build_box import E, FACES, col, hf, lateral, ng, np, parse, topology_rotations, write_part

source=here/'input.na'
live=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V29_Armor_Box_Installed.na'
outputs=here.parents[1]/'outputs'
target=outputs/'Petropavlovsk_V30_Hull_Refined.na'
assert hf(live)==hf(source)=='45f02eb9f7862f27ab222b69ca8087536c78d90a564da992f99197ad2553316a'
root=E.parse(source).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
base=outputs/'Petropavlovsk_V29_Armor_Box_Installed.na'
old_hull=here.parent/'petro_armor_install/lib_ship.na'
assert hf(base)=='3bc8779c19f6b60633e4fb854eb8bae6d667fa09bd35eeece9332155545f9b3b'
assert hf(old_hull)=='216f0ab412a8dd0c1ed98ead1497bf2a5b93c0c187187000d295186239c02a74'
_,published=parse(base)
_,stock=parse(old_hull)
orders=topology_rotations()
marks={k:[i for i,p in parts.items() if col(p)==k] for k in ('0000FF','00FF00')}
assert {k:len(v) for k,v in marks.items()}=={'0000FF':48,'00FF00':64}
assert parts.keys()==published.keys()
modified={}
replacement={}
removed=set()
tolerance=3e-5
blue_error=[]
green_error=[]

def mesh(p):
    return ng.mesh(p)[0]

def armor(i):
    return parts[i].find('armor').get('value')

def create(i,v,source_color):
    p,q,_=write_part(parts[i],i,v,armor(i),orders)
    color=p.find('color')
    color.attrib.clear()
    color.attrib.update(source_color.find('color').attrib)
    assert abs(q-mesh(p)).max()<2e-8
    modified[i]=p
    return p

def side_from_yz(triangles, positions, sign):
    widths=np.full(len(positions),np.nan)
    for triangle in triangles:
        u,v,w=triangle[:,1:]
        jac=np.column_stack((v-u,w-u))
        if abs(np.linalg.det(jac))<1e-10:
            continue
        uv=(positions-u)@np.linalg.inv(jac).T
        inside=(uv>=-1e-8).all(1)&(uv.sum(1)<=1.+1e-8)
        width=sign*(triangle[0,0]+uv@(triangle[1:,0]-triangle[0,0]))
        old=widths[inside]
        widths[inside]=np.where(np.isnan(old),width[inside],np.maximum(old,width[inside]))
    return widths

def exterior(v,sign):
    # Ignore inner wall, ends and top/bottom when sampling a side.
    v=v.copy()
    tris=v[ng.F]
    y=np.unique(v[:,1])
    layer_select=np.min(sign*tris[:,:,0],axis=1)>0
    if (sign*v[:,0]>0).all():
        normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
        layer_select=(sign*normals[:,0]>1e-10)
    return tris[layer_select]

def surface_error(old,new,sign):
    low=np.concatenate(old).min(0)
    high=np.concatenate(old).max(0)
    ys=np.linspace(low[1]+.00006,high[1]-.00006,81)
    zs=np.linspace(low[2]+.00006,high[2]-.00006,181)
    positions=np.column_stack([m.ravel() for m in np.meshgrid(ys,zs)])
    before=side_from_yz(np.concatenate([exterior(v,sign) for v in old]),positions,sign)
    after=side_from_yz(np.concatenate([exterior(v,sign) for v in new]),positions,sign)
    assert np.isfinite(before).all() and np.isfinite(after).all()
    return float(abs(before-after).max())

def record(kept, old):
    for i in old:
        if i!=kept:
            replacement[i]=kept
            removed.add(i)

blue=defaultdict(list)
for i in marks['0000FF']:
    v=mesh(parts[i])
    assert armor(i)=='32'
    assert abs(v[:,0].min()+v[:,0].max())<tolerance
    zlo,zhi=v[:,2].min(),v[:,2].max()
    halfway=-7.800049
    zone=0 if v[:,1].max()<=halfway+tolerance else 1
    blue[(round(zlo,4),round(zhi,4),zone)].append(i)
assert len(blue)==6 and all(len(v)==8 for v in blue.values())
blue_sections=0
for (_,_,zone),members in blue.items():
    members.sort(key=lambda i:mesh(parts[i])[:,1].min())
    group_size=4 if zone==0 else 2
    for offset in range(0,len(members),group_size):
        ids=members[offset:offset+group_size]
        levels=[mesh(parts[i]) for i in ids]
        template=levels[0]
        highest=levels[-1]
        assert all(abs(a[:,1].max()-b[:,1].min())<tolerance for a,b in zip(levels,levels[1:]))
        v=template.copy()
        for k in np.flatnonzero(v[:,1]>v[:,1].mean()):
            tests=(np.sign(v[k,0])==np.sign(highest[:,0])) & (abs(highest[:,2]-v[k,2])<tolerance)
            tests&=abs(highest[:,1]-highest[:,1].max())<tolerance
            hit,=highest[tests]
            v[k]=hit
        x=ids[0]
        p=create(x,v,published[x])
        for sign in (-1,1):
            blue_error.append(surface_error(levels,[mesh(p)],sign))
        record(x,ids)
        blue_sections+=1

blocks=defaultdict(list)
for i in published:
    if i in stock:parent=i
    blocks[parent].append(i)

def cut_side(side, parent):
    direction=1 if side[:,2].mean()>0 else -1
    tip={1:56.44719174,-1:65.38119174}[direction]
    across=[(mask,idx) for (mask,_),idx in FACES.items()
            if np.allclose(side[idx,1:],side[idx^mask,1:],atol=1e-8,rtol=0)]
    assert len(across)==2
    mask,outer=max(across,key=lambda m:np.mean(abs(side[m[1],0])))
    end=outer[direction*side[outer,2]>direction*side[outer,2].mean()]
    zmask=int(end[0]^min((i for i in outer if i not in end),
                        key=lambda i:abs(side[i,1]-side[end[0],1])))
    start=end^zmask
    assert set(start)==set(outer)-set(end)
    assert np.allclose(side[start,1],side[end,1],atol=tolerance,rtol=0)
    a,b=side[start],side[end]
    s0=direction*a[:,2]+.42*abs(a[:,0])
    s1=direction*b[:,2]+.42*abs(b[:,0])
    ratio=(tip-s0)/(s1-s0)
    assert ((ratio>0)&(ratio<1)).all()
    joint=a+(b-a)*ratio[:,None]
    inn=joint.copy()
    inn[:,0]-=np.sign(joint[:,0])
    head,tail=side.copy(),side.copy()
    head[end],head[end^mask]=joint,inn
    tail[start],tail[start^mask]=joint,inn
    assert abs(head[end]-tail[start]).max()==0
    return head,tail

green=set(marks['00FF00'])
parents={i:ids for i,ids in blocks.items() if green.intersection(ids)}
assert len(parents)==16 and all(len(ids)==8 for ids in parents.values())
assert green<=set().union(*(set(ids) for ids in parents.values()))
green_modes=Counter()
before_armor={}
for parent, ids in parents.items():
    ref=stock[parent]
    v=mesh(ref)
    split_needed=any(armor(ids[j])!=armor(ids[j+2]) for j in (0,4))
    for row,base_side in enumerate(lateral(v,1.)):
        sign=np.sign(base_side[:,0].mean())
        side_ids=ids[4*row:4*row+4]
        assert len(side_ids)==4 and all(sign*mesh(parts[i])[:,0].mean()>0 for i in side_ids)
        first,second,third,fourth=side_ids
        assert armor(first)==armor(second) and armor(third)==armor(fourth)
        before_armor[parent,row]=(armor(first),armor(third))
        if not split_needed:
            created=[create(first,base_side,ref)]
            record(first,side_ids)
            green_modes['single']+=1
        else:
            primary,outer=cut_side(base_side,parent)
            created=[create(first,primary,ref),create(third,outer,ref)]
            record(first,(first,second))
            record(third,(third,fourth))
            green_modes['paired']+=1
        for elem in created:
            w=mesh(elem)
            assert len(np.unique(w.round(5),axis=0))==8
        green_error.append(surface_error([base_side],[mesh(elem) for elem in created],sign))

print('Maximum width errors',max(blue_error),max(green_error),flush=True)
assert max(blue_error)<.005
assert max(green_error)<.06
assert not set(modified)&removed

for index in reversed(range(len(ship))):
    p=ship[index]
    if p.tag!='part':
        continue
    i=int(p.get('instanceId'))
    if i in removed:
        del ship[index]
    elif i in modified:
        ship[index]=modified[i]

for g in ship.findall('./partGroups/group'):
    ids=[int(x) for x in g.get('ids').split(',')]
    changed=list(dict.fromkeys(replacement.get(i,i) for i in ids))
    if changed!=ids:
        g.set('ids',','.join(map(str,changed)))
        primary=int(g.get('primary'))
        g.set('primary',str(replacement.get(primary,primary)))

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
verified=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in verified.findall('part')}
assert saved.keys()==parts.keys()-removed and len(saved)==len(verified.findall('part'))
assert all(E.tostring(saved[i])==E.tostring(p) for i,p in parts.items()
           if i not in removed and i not in modified)
assert all(p.find('armor').attrib==parts[i].find('armor').attrib for i,p in modified.items())
assert not any(col(p) in marks for p in saved.values())
for i in modified:
    w,f=ng.mesh(saved[i])
    assert w[:4,2].mean()>w[4:,2].mean() and ng.volume(w,f)>1e-8
for g in verified.findall('./partGroups/group'):
    ids=[int(x) for x in g.get('ids').split(',')]
    assert len(ids)==len(set(ids)) and set(ids)<=saved.keys() and int(g.get('primary')) in ids
assert hf(source)==hf(live)
with target.open('xb') as f:
    f.write(raw)
assert target.read_bytes()==raw
print('BLUE',len(marks['0000FF']),'->',blue_sections,'maximum lateral surface error m',max(blue_error))
print('GREEN',sum(len(ids) for ids in parents.values()),'->',sum(green_modes.values())+green_modes['paired'],
      green_modes,'maximum lateral surface error m',max(green_error))
print('ALL',len(parts),'->',len(saved),'SHA256',hf(target))

