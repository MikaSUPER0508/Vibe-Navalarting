from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path
import sys

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from build_box import E, FACES, col, hf, lateral, ng, np, parse, topology_rotations, write_part

outputs=here.parents[1]/'outputs'
base=here/'lib_ship.na'
user_armor=here/'lib_armor.na'
target=outputs/'Petropavlovsk_V29_Armor_Box_Installed.na'
assert hf(base)=='216f0ab412a8dd0c1ed98ead1497bf2a5b93c0c187187000d295186239c02a74'
assert hf(user_armor)=='5e8634c54a1b340708e837712c796d859ab62e6631fe585b2fe89919d7b94d8d'
root=E.parse(base).getroot()
ship=root.find('ship')
parts={int(p.get('instanceId')):p for p in ship.findall('part')}
_,armor=parse(user_armor)
_,prebox=parse(here.parent/'petro_armor_box/input.na')
_,construction=parse(outputs/'Petropavlovsk_ARMORTEST_Armor_Box.na')
_,extract=parse(here.parent/'petro_armor_box/original_extract.na')
orders=topology_rotations()
used=set()
next_id=max(parts)+1
expansion={}
side_replacements={}
internal=[]
exposed=[]
tolerance=.00016

def mesh(p):
    return ng.mesh(p)[0]

def tint(p, original):
    color=p.find('color')
    color.attrib.clear()
    color.attrib.update(original.find('color').attrib)

def new_id():
    global next_id
    i=next_id
    next_id+=1
    return i

def make(template, i, v, color_source, armor_value=None):
    if armor_value is None:
        armor_value=template.find('armor').get('value')
    p,q,_=write_part(template,i,v,armor_value,orders)
    tint(p,color_source)
    assert q[:4,2].mean()>q[4:,2].mean()
    return p

def same(v,w):
    d=np.linalg.norm(v[:,None,:]-w[None,:,:],axis=2)
    return d.min(0).max()<tolerance and d.min(1).max()<tolerance

def half_face(v):
    # The face farthest from the centerline is the exterior original panel.
    matches = [ids for (mask,_),ids in FACES.items()
               if np.allclose(v[ids,1:],v[ids^mask,1:],atol=1e-8,rtol=0)]
    assert len(matches)==2
    return max(matches,key=lambda x:np.mean(np.abs(v[x,0])))

def slice_poly(triangle, values, side):
    polygon=[]
    for p,q,a,b in zip(triangle,np.roll(triangle,-1,axis=0),values,np.roll(values,-1)):
        if side*a >= -1e-10:
            polygon.append(p)
        if a*b < -1e-20:
            polygon.append(p+(q-p)*(a/(a-b)))
    return np.array(polygon)

def extrude(poly, sign):
    # The native quad is triangulated from vertex slots 0,1,5,4, with
    # winding reversed. A triangular prism repeats the last corner.
    if len(poly)==3:
        poly=np.concatenate((poly,poly[-1:]))
    assert len(poly)==4
    v=np.empty((8,3))
    ii=np.array([0,1,5,4])
    v[ii]=poly[::-1]
    v[ii^2]=v[ii]-np.array([sign,0.,0.])
    return v

def preserve_surface_strip(full, direction, tip, side):
    outer=half_face(full)
    tris=[full[idx] for idx in ng.F if set(idx)<=set(outer)]
    assert len(tris)==2
    sign=np.sign(full[:,0].mean())
    by_region=([],[])
    areas=[]
    for tri in tris:
        values=direction*tri[:,2]+.42*np.abs(tri[:,0])-tip
        whole_area=np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))/2
        total=0.
        for j,region in enumerate((-1,1)):
            poly=slice_poly(tri,values,region)
            if len(poly)<3:
                continue
            area=sum(np.linalg.norm(np.cross(poly[k]-poly[0],poly[k+1]-poly[0]))/2
                     for k in range(1,len(poly)-1))
            total+=area
            by_region[j].append(extrude(poly,sign))
        assert abs(total-whole_area)<1e-8
        areas.append(total)
    assert all(by_region)
    return by_region

lineage=defaultdict(list)
for i in construction:
    if i in prebox:
        parent=i
    lineage[parent].append(i)
side_sources={i:list(lineage[i][:2]) for i in prebox if i in extract}
side_sources[36]=[3,1]
splices=[i for i in range(14407,14415) if i in armor]+[i for i in range(14425,14435) if i in armor]
mesh_splices={i:mesh(armor[i]) for i in splices}
counter=Counter()

for parent,sides in side_sources.items():
    stock=parts[parent]
    assert same(mesh(stock),mesh(extract[parent]))
    if not set(sides)&armor.keys():
        continue
    assert set(sides)<=armor.keys()
    installed=[]
    for aid,full in zip(sides,lateral(mesh(stock),1.)):
        candidate=armor[aid]
        v=mesh(candidate)
        assert np.sign(v[:,0].mean())==np.sign(full[:,0].mean())
        if same(v,full):
            batches=[(candidate,[full],None)]
            counter['full side panels']+=1
        else:
            direction=1 if v[:,2].mean()>0 else -1
            tip=(direction*v[:,2]+.42*np.abs(v[:,0])).max()
            assert abs(tip-(56.44719174 if direction==1 else 65.38119174))<tolerance
            extend=[]
            for i,w in mesh_splices.items():
                if w[:,0].mean()*v[:,0].mean()<0:
                    continue
                if abs(w[:,1].min()-v[:,1].min())>tolerance or abs(w[:,1].max()-v[:,1].max())>tolerance:
                    continue
                if abs((direction*w[:,2]).max()-(direction*full[:,2]).max())<tolerance:
                    extend.append(i)
            assert len(extend)<=1
            inner,outer=preserve_surface_strip(full,direction,tip,stock)
            batches=[(candidate,inner,None)]
            if extend:
                splice=extend[0]
                used.add(splice)
                batches.append((armor[splice],outer,None))
                counter['preserved original armor splices']+=1
            else:
                batches.append((stock,outer,stock.find('armor').get('value')))
                counter['restored shell continuations']+=1
        used.add(aid)
        for model,solids,value in batches:
            for v in solids:
                uid=parent if not installed else new_id()
                try:
                    installed.append(make(model,uid,v,stock,value))
                except AssertionError:
                    # Rotating the prism along its ring preserves both exterior
                    # triangles and gives the forward lettering a valid face.
                    ring=np.array([0,1,5,4])
                    for turn in (1,2,3):
                        order=np.arange(8)
                        order[ring]=np.roll(ring,turn)
                        order[ring^2]=order[ring]^2
                        try:
                            installed.append(make(model,uid,v[order],stock,value))
                            break
                        except AssertionError:
                            continue
                    else:
                        raise
    assert installed
    expansion[parent]=[int(p.get('instanceId')) for p in installed]
    side_replacements[parent]=installed

assert len(side_replacements)==247 and set(splices)<=used
for aid,found in [(9,1836),(10,1837),(15,1838)]:
    old=parts[found]
    p=deepcopy(old)
    va,v=mesh(armor[aid]),mesh(p)
    assert np.allclose(va[:,:][:,[0,2]],v[:,[0,2]],atol=tolerance,rtol=0) or np.allclose(np.sort(va[:,[0,2]],axis=0),np.sort(v[:,[0,2]],axis=0),atol=tolerance,rtol=0)
    top,bottom=v[:,1].max(),va[:,1].min()
    p.find('position').set('y',ng.fmt((top+bottom)/2,9))
    p.find('data').set('length',ng.fmt(top-bottom,9))
    p.find('armor').attrib.update(armor[aid].find('armor').attrib)
    view=mesh(p)
    assert abs(view[:,1].max()-top)<1e-8 and abs(view[:,1].min()-bottom)<1e-8
    old_top=v[v[:,1]>=top-1e-8]
    assert np.max(abs(view[view[:,1]>=top-1e-8]-old_top))<1e-8
    used.add(aid)
    side_replacements[found]=[p]

interior_groups=defaultdict(list)
for aid,p in armor.items():
    if aid in used:
        continue
    v=mesh(p)
    assert p.get('id')=='701'
    ylow,yhigh=v[:,1].min(),v[:,1].max()
    if aid in {14478,14479}:
        tag, donor = 'longitudinal walls', 36
    elif yhigh-ylow < .11 and yhigh > 3.29:
        tag, donor = 'upper deck', 36
    elif yhigh-ylow < .11 and yhigh < 1.41 and ylow > 1.29:
        tag, donor = 'lower deck', 13624
    else:
        tag = 'end bulkheads'
        fore=v[:,2].mean()>0
        candidates=[i for i in side_sources if all(abs(a-b)<tolerance for a,b in
                    zip((ylow,yhigh),(mesh(parts[i])[:,1].min(),mesh(parts[i])[:,1].max())))
                    and (mesh(parts[i])[:,2].min()>49.99 if fore else mesh(parts[i])[:,2].max()<-59.99)]
        assert candidates,(aid,ylow,yhigh)
        donor=candidates[0]
    clone=deepcopy(p)
    clone.set('instanceId',str(new_id()))
    tint(clone,parts[donor])
    assert clone.find('armor').attrib==p.find('armor').attrib
    interior_groups[tag].append((aid,clone))
    internal.append(clone)
    assert np.array_equal(mesh(clone),v)

assert {tag:len(li) for tag,li in interior_groups.items()}=={
    'upper deck':18,'lower deck':18,'end bulkheads':38,'longitudinal walls':2}
for index in reversed(range(len(ship))):
    part=ship[index]
    if part.tag!='part':
        continue
    i=int(part.get('instanceId'))
    if i in side_replacements:
        ship[index]=side_replacements[i][0]
        for p in reversed(side_replacements[i][1:]):
            ship.insert(index+1,p)
groups=ship.find('partGroups')
ix=list(ship).index(groups)
for p in reversed(internal):
    ship.insert(ix,p)
for g in groups:
    old=[int(x) for x in g.get('ids').split(',')]
    ids=[m for i in old for m in expansion.get(i,[i])]
    if g.get('hotkey')=='0':
        ids.extend(int(p.get('instanceId')) for tag in ('upper deck','lower deck') for _,p in interior_groups[tag])
    if g.get('hotkey')=='3':
        ids.extend(int(p.get('instanceId')) for tag in ('end bulkheads','longitudinal walls') for _,p in interior_groups[tag])
    if ids!=old:
        g.set('ids',','.join(map(str,ids)))

E.indent(root,space='  ')
raw=E.tostring(root,encoding='utf-8')+b'\n'
checked=E.fromstring(raw).find('ship')
saved={int(p.get('instanceId')):p for p in checked.findall('part')}
assert len(saved)==len(checked.findall('part')) and checked.attrib==ship.attrib
for i,p in parts.items():
    if i not in side_replacements:
        assert E.tostring(saved[i])==E.tostring(p)
for i,models in side_replacements.items():
    for p in models:
        assert p.find('color').attrib==parts[i].find('color').attrib
        uid = int(p.get('instanceId'))
        assert np.array_equal(mesh(saved[uid]),mesh(p))
        v,f=ng.mesh(saved[uid])
        assert ng.volume(v,f)>1e-8
        if p.get('id')=='701':
            assert v[:4,2].mean()>v[4:,2].mean()
for g in checked.findall('./partGroups/group'):
    ids=list(map(int,g.get('ids').split(',')))
    assert int(g.get('primary')) in ids and set(ids)<=saved.keys()
assert Counter(col(p) for p in saved.values())['FF0000']==Counter(col(p) for p in parts.values())['FF0000']
assert all(col(p) not in ('FF0000','00FF00','FFFF00','0000FF') for p in internal+[p for models in side_replacements.values() for p in models])
candidate=here/'candidate.na'
candidate.write_bytes(raw)
# The publish step follows independent shell-silhouette validation.
print('Base count',len(parts),'new count',len(saved),'converted hull cells',len(expansion),'extended foundations',3)
print(counter,'internal', {k:len(v) for k,v in interior_groups.items()})
print('SHA256',hf(candidate))

