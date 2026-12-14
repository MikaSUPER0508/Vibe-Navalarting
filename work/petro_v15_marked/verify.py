from base import *
from check_and_snap import local_meshes
from contact_checks import aperture_probe,rail_support,surveyed_openings
from scipy.spatial.distance import cdist
from shapely.geometry import Point
from floors import perimeter_wall_ids
file=WD/'candidate.na'
result,now=load(file)
b=json.loads((WD/'build.json').read_text('utf8'))
assert b['candidate_sha256']==sha(file) and b['source_sha256']==sha(snap)
added={int(i) for i in b['added']};removed={int(i) for i in b['removed']}
assert added==now.keys()-by.keys() and removed==by.keys()-now.keys()
changed={i for i in now.keys()&by.keys() if canon(now[i])!=canon(by[i])}
permitted={657,*b['waves']['restored_outer']}
for f in b['floors']:
    permitted.update(f['restored_floor_edges']+f['lowered_walls']+[a for a,_ in f['base_finish']])
assert not changed-permitted,(changed-permitted)
for g,group_ids in groups(result):
    orig_members=next(s for og,s in groups(root) if og.get('hotkey')==g.get('hotkey'))
    assert (group_ids-orig_members)<=added and (orig_members-group_ids)<=removed
    assert not (group_ids-now.keys())-(orig_members-by.keys())
wood=[]
# Decode actual game meshes. 1669 uses the previously evaluated native patch,
# whose local parameters must be identical before that proof can be reused.
_,previous=load(AUD/'input.na')
for i,e in now.items():
    if e.get('id')=='1669':
        for key in e:
            if key.tag not in ('position','rotation','scale','color','armor'):
                assert canon(key)==canon(previous[i].find(key.tag))
world={i:(v,f) for i,v,f in local_meshes(now)}
with np.load(WD/'extra.npz') as extra:
    for i,e in now.items():
        key=e.get('id')
        if 'v'+key in extra:
            world[i]=(vec(e,'position')+(extra['v'+key]*vec(e,'scale'))@ng.rotation(e.find('rotation')).T,extra['f'+key])
assert all(np.isfinite(v).all() and len(f)>0 and f.min()>=0 and f.max()<len(v) for v,f in world.values())
missing=Counter(now[i].get('id') for i in now.keys()-world.keys())
ropes=0
for i,e in now.items():
    if e.get('id')=='251':
        node=e.find('rope');s=np.array([float(node.get('start'+a)) for a in 'XYZ']);t=np.array([float(node.get('end'+a)) for a in 'XYZ'])
        span=np.linalg.norm(((s-t)*vec(e,'scale'))@ng.rotation(e.find('rotation')).T)
        assert np.isfinite(span) and span>0 and float(node.get('diameter'))>0 and int(node.get('sides'))>=3
        ropes+=1
assert not set(missing)-{'251'},missing
for i in added:
    v,faces=world[i]
    if now[i].get('id') in ('0','701'):assert ng.volume(v,faces)>1e-10,(i,ng.volume(v,faces))
# Compare all common geometry in the eight passages to the latest V14.
oldgeo=dict(world)
for i in added:oldgeo.pop(i,None)
for i in removed|changed:
    if by[i].get('id') in ('0','701'):oldgeo[i]=ng.mesh(by[i])
open0=aperture_probe(oldgeo)
# The floor on which the lower end of a ladder lands has its own finish.
# Exclude only that finish at its designated opening when testing headroom.
open1=[]
landing_checks=[]
for ht,rec in zip([h for h,_,_ in surveyed_openings()],open0):
    landing={22.0755:19.776,33.1395:30.75}.get(ht)
    lower={k for row in b['floors'] if row['y']==landing for _,k in row['base_finish']}
    if lower:
        assert all(world[k][0][:,1].max()<=landing+.051 for k in lower)
        landing_checks.append([ht,landing,landing+.05])
    subset={k:val for k,val in world.items() if k not in lower}
    batch=aperture_probe(subset)
    open1.append(batch[len(open1)])
for old,new in zip(open0,open1):
    if new['blocked']:
        print('opening diagnostic',new['y'],{i:len(p) for i,p in old['blocked'].items()},{i:len(p) for i,p in new['blocked'].items()},[(i,record(now[i])) for i in new['blocked']],flush=True)
    assert all(set(pts)<=set(old['blocked'].get(i,[])) for i,pts in new['blocked'].items()),(old['y'],new['blocked'].keys())
holes=surveyed_openings()
align=[];cmax=0;hmax=0;ext=[]
for row in b['floors']:
    y=row['y']
    for i,k in row['base_finish']:
        p=now[i];q=now[k];v=world[i][0];w=world[k][0]
        top=v[v[:,1]>y-.025];under=w[w[:,1]<y+.025]
        clearance=max(cdist(top,under).min(1));cmax=max(cmax,clearance)
        delta=float(np.ptp(w[:,1]));hmax=max(hmax,abs(delta-.05))
        assert clearance<.001 and abs(delta-.05)<.0002,(i,k,clearance,delta)
        for yh,mask,_ in holes:
            if y==yh:
                overlap=flat_top(q,w[:,1].max()).intersection(mask.buffer(-.001)).area
                assert overlap<.000005,(y,i,k,overlap)
    for i in row['lowered_walls']:
        v=world[i][0]
        assert abs(v[:,1].min()-(y-.112))<.001 and abs(v[:,1].max()-oldgeo[i][0][:,1].max())<.001
    for i in row['arc_walls_frozen']+row['existing_disks_or_round_assemblies']:
        assert canon(by[i])==canon(now[i])
    align.append(dict(y=y,layers=len(row['base_finish']),walls=len(row['lowered_walls']),restored_edges=len(row['restored_floor_edges'])))
for wing in {r['wing'] for r in b['waves']['interior']}:
    assert canon(now[wing])==canon(by[wing])
for i in b['waves']['restored_outer']:
    assert np.max(abs(world[i][0]-ng.mesh(pre[i])[0]))<.001
# Point-to-triangle distance checks target the upper face of assembled panels
# exclusively. Built-in funnel blocks play no role in the witness geometry.
def distance(p,tri):
    a,c,d=tri[:,0],tri[:,1],tri[:,2]
    u=c-a;v=d-a;n=np.cross(u,v)
    n2=(n*n).sum(1);good=n2>1e-14
    dot=((p-a)*n).sum(1);q=p-n*(dot/np.maximum(n2,1e-20))[:,None]
    weights=[(np.cross(y-x,q-x)*n).sum(1)/np.maximum(n2,1e-20) for x,y in ((a,c),(c,d),(d,a))]
    interior=good&(np.min(weights,axis=0)>=-1e-9)
    ds=[np.linalg.norm(p-q[interior],axis=1).min()] if interior.any() else []
    for x,y in ((a,c),(c,d),(d,a)):
        s=y-x;t=np.clip(((p-x)*s).sum(1)/np.maximum((s*s).sum(1),1e-20),0,1)
        ds.append(np.linalg.norm(p-x-t[:,None]*s,axis=1).min())
    return min(ds)
funnel=[]
for funnelrow in b['frames']:
    lab=funnelrow['funnel'];panels=sorted(i for i in by if tags.get(str(i))==f'funnel_{lab}_hood')[-36:]
    assert len(panels)==36 and all(now[i].get('id')=='701' and canon(now[i])==canon(by[i]) for i in panels)
    tris=[]
    for i in panels:
        v,f=world[i];sel=np.arange(4,8) if v[4:,1].mean()>v[:4,1].mean() else np.arange(4)
        tris.extend(v[[t for t in f if set(t)<=set(sel)]])
    tr=np.asarray(tris);dists=[]
    for i in funnelrow['parts']:
        assert now[i].get('id')=='0' and color(now[i])=='101010'
        if b['added'][str(i)]=='black_funnel_rib_tip':
            v=world[i][0];dists.append(min(distance(x,tr) for x in (v[:24].mean(0),v[24:].mean(0))))
    assert len(dists)==16 and max(dists)<.001,(lab,max(dists))
    funnel.append(dict(name=lab,assembled_lip_panel_ids=panels,spokes=16,parts=len(funnelrow['parts']),maximum_endpoint_distance_mm=float(max(dists)*1e3)))
# Evaluate all native deck-rail bases and explicitly isolate the newly installed runs.
r=rail_support(now,world);newruns={o['id'] for o in b['rails']['runs']}
gaps=[(i,v) for i in newruns for v in r[i]['foot_gap_mm'] if v is None or v>1.001]
assert not gaps,gaps
print('rail outliers',gaps[:12],flush=True)
js('rail_foot_check.json',{str(i):r[i] for i in newruns})
print('floors',cmax,hmax,'holes',[(x['y'],x['open_samples']) for x in open1],'funnels',[(f['name'],f['maximum_endpoint_distance_mm']) for f in funnel],flush=True)
js('validation.json',dict(sha256=sha(file),input_sha256=sha(snap),parts=len(now),unchanged_original=len(by)-len(changed)-len(removed),changed=sorted(changed),removed=sorted(removed),added=sorted(added),full_meshes=len(world),procedural_ropes=ropes,layer_checks=align,maximum_layer_fit_mm=cmax*1000,maximum_thickness_error_mm=hmax*1000,openings=[dict(y=n['y'],samples=n['count'],before=o['open_samples'],after=n['open_samples']) for o,n in zip(open0,open1)],funnel_contact=funnel,rail_foot_sample_count=sum(len(r[i]['foot_gap_mm']) for i in newruns),new_rail_outliers=gaps,game_test=False))

