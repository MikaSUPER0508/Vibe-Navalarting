from layout import *
from contact_checks import DeckSurfaces,rail_support
from check_and_snap import local_meshes
from check_curves import hits_along
from shapely import contains_xy
from scipy.spatial.distance import cdist
from bearing import roofs
candidate=D/'candidate.na';root2,nb=load(candidate);B=json.loads((D/'build.json').read_text('utf8'))
assert sha(candidate)==B['candidate_sha256']
a={int(q) for q in B['added']};r={int(q) for q in B['removed']}
assert nb.keys()-by.keys()==a and by.keys()-nb.keys()==r
changed={i for i in nb.keys()&by.keys() if canon(by[i])!=canon(nb[i])}
decl={int(q) for q in B['changed']}|set(B['body_roofs_raised'])
assert not changed-decl,changed-decl
for g,ss in groups(root2):
 assert not ss-nb.keys(),(g.attrib,ss-nb.keys())
def meshdb(parts):
 db={i:(v,f) for i,v,f in local_meshes(parts)}
 for asset in [V15/'extra.npz',D/'rails.npz']:
    with np.load(asset) as raw:
        data={k[1:]:(raw[k],raw['f'+k[1:]]) for k in raw.files if k.startswith('v')}
    for i,e in parts.items():
        k=e.get('id')
        if k in data:
            v,f=data[k];db[i]=vec(e,'position')+(v*vec(e,'scale'))@ng.rotation(e.find('rotation')).T,f
 return db
ng0=meshdb(by);ng1=meshdb(nb)
for i in a|changed:
 v,f=ng1[i]
 assert np.isfinite(v).all()
 if nb[i].get('id') in ('701','0'):assert abs(ng.volume(v,f))>1e-10,(i,np.ptp(v,axis=0))
levels16={}
def floors():
 rr=[]
 for row in B['floors']:
    y=row['y'];pair=next(p['base_finish'] for p in P15['floors'] if p['y']==y);domain,nominal=deck_refs(y,pair)
    thick,rising=roofs(nb,set(strong)|{i for row0 in B['body_cuts'] for i in row0['extra']},y)
    # Read union footprints back from saved parts, independently of their labels.
    under=closed([flat_top(nb[i],y) for i in row['slab']],.00002)
    top=closed([flat_top(nb[i],y+.01) for i in row['finish']],.00002)
    levels16[y]=top
    overlap=under.intersection(thick.buffer(-.001)).area
    gap=top.difference(thick.union(under).union(rising).buffer(.001)).area
    ws=[footprint(nb[s['id']]) for s in B['walls'] if s['tier']==y and s['action']=='wall']
    intended=domain.difference(closed(ws)).difference(mask(y)).difference(rising)
    if y==8.5755:intended=intended.union(closed([footprint(e) for i,e in by.items() if tags.get(str(i))=='funnel_front_barrel']).difference(mask(y)))
    err=top.symmetric_difference(intended).area
    print('floor',y,round(overlap,5),round(gap,5),round(err,5))
    rr.append(dict(y=y,slab_into_foundation_m2=overlap,finish_without_base_m2=gap,footprint_difference_m2=err,area=top.area))
 return rr
def aperture(db,parts):
 status=[]
 for j,h,l,m in passages:
    xmin,zmin,xmax,zmax=m.bounds
    xx,zz=np.meshgrid(np.linspace(xmin+.065,xmax-.065,9),np.linspace(zmin+.065,zmax-.065,13))
    points=np.c_[xx.ravel(),zz.ravel()]
    issues={}
    for i,(v,f) in db.items():
        if parts[i].get('id') not in ('0','701','1669'):continue
        lo=v.min(0);hi=v.max(0)
        if lo[0]>xmax or hi[0]<xmin or lo[2]>zmax or hi[2]<zmin or hi[1]<l+.014 or lo[1]>h+.015:continue
        buckets=defaultdict(list)
        for ix,ys in hits_along(points,v[f],[0,2],1):
            for k,yy in zip(ix,ys):buckets[int(k)].append(float(yy))
        blocked=[]
        for k,pos in buckets.items():
            hits=np.unique(np.round(pos,6))
            if any(min(b,h+.015)-max(a,l+.014)>.0005 for a,b in zip(hits[::2],hits[1::2])):blocked.append(k)
        if blocked:issues[i]=len(blocked)
    status.append(dict(index=j,upper=h,lower=l,samples=len(points),obstructions=issues))
 return status
def rails():
 deck=DeckSurfaces(nb,ng1);out=[]
 for s in B['walls']:
    if s['action']!='low_rail':continue
    i=s['id'];v,_=ng1[i];feet=np.unique(np.round(v[v[:,1]<v[:,1].min()+.0002],7),axis=0)
    top=levels16[s['tier']]
    outside=[p for p in feet if not top.buffer(.001).covers(Point(p[[0,2]]))]
    out.append(dict(id=i,height=float(np.ptp(v[:,1])),base_y=float(v[:,1].min()),count=len(feet),overhang=len(outside),max_foot_outside_mm=max([top.distance(Point(p[[0,2]]))*1000 for p in outside]+[0])))
 return out
if __name__=='__main__':
 fr=floors();old=aperture(ng0,by);new=aperture(ng1,nb);rail=rails()
 print('old/new',[(m['index'],m['upper'],m['obstructions'],n['obstructions']) for m,n in zip(old,new)])
 print('rail',[(s['id'],s['overhang'],round(s['max_foot_outside_mm'],2)) for s in rail])
 dump('validation.json',dict(sha256=sha(candidate),input_sha256=sha(D/'input.na'),parts=len(nb),unchanged=len(by)-len(changed)-len(r),changed=sorted(changed),floors=fr,stairs_before=old,stairs_after=new,marked_rails=rail,offline=True))

