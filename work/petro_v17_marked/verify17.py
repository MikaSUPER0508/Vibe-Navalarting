from build17 import *
from verify16 import meshdb,aperture
from contact_checks import rail_support,aperture_probe

candidate=D/'candidate.na'
b=json.loads((D/'build17.json').read_text('utf8'))
root17,parts=load(candidate)
assert sha(candidate)==b['candidate_sha256']
added=set(map(int,b['added']));removed=set(map(int,b['removed']));changed=set(map(int,b['changed']))
assert parts.keys()-current.keys()==added and current.keys()-parts.keys()==removed
assert {i for i in current.keys()&parts.keys() if canon(parts[i])!=canon(current[i])}==changed
assert (original.keys()-current.keys()).isdisjoint(parts.keys())
for group,ids in groups(root17):
    assert ids<=parts.keys(),(group.attrib,ids-parts.keys())
mesh0=meshdb(current);mesh1=meshdb(parts)
for i in added|changed:
    v,f=mesh1[i]
    assert np.isfinite(v).all()
    if parts[i].get('id') in ('0','701'):
        assert abs(ng.volume(v,f))>1e-8,i
yellow=b['colored']['yellow'][0]
assert parts[yellow].get('id')=='0'
assert np.max(abs(np.array(bounds(parts[yellow]))-bounds(current[yellow])))<.000001
assert footprint(parts[yellow]).symmetric_difference(footprint(current[yellow])).area<.00005

y=6.3255
ids=b16['floors'][0]['finish']+b['colored']['red_floor_added']
roofs=closed([flat_top(parts[i],y) for i in b['colored']['red']])
floor=deck_surface(parts,y,ids)
missing=roofs.difference(floor.buffer(.001)).area
assert missing<.001,missing

y=17.5755
deck=deck_surface(parts,y,next(s['finish'] for s in b16['floors'] if s['y']==y))
newrail=[]
for r in b['rails']:
    i=r['id'];v,f=mesh1[i];feet=v[v[:,1]<v[:,1].min()+.0002]
    gap=max(deck.distance(Point(p[[0,2]])) for p in feet)
    newrail.append(dict(id=i,span_m=float(np.linalg.norm(np.array(r['a'])-r['b'])),height_m=float(np.ptp(v[:,1])),foot_plan_gap_m=gap))
print('rails',newrail)

y=13.0755
floor_ids=next(s['finish'] for s in b16['floors'] if s['y']==y)
near=box(-3.20,15.30,3.20,18.55)
assert deck_surface(parts,y,floor_ids).intersection(near).area<.0002

old_stairs=aperture(mesh0,current)
new_stairs=aperture(mesh1,parts)
assert all(not s['obstructions'] for s in new_stairs),[s for s in new_stairs if s['obstructions']]
pre=rail_support(current,mesh0);post=rail_support(parts,mesh1)
lost={i:sum(a is not None and a<=1 and (b is None or b>1) for a,b in zip(pre[i]['foot_gap_mm'],post[i]['foot_gap_mm'])) for i in pre.keys()&post.keys()}
lost={i:n for i,n in lost.items() if n}
print('lost existing feet',lost)
assert not lost,lost
report_json('verification17.json',dict(sha256=sha(candidate),parts=len(parts),input_sha256=b['input_sha256'],input_user_deletions=len(original.keys()-current.keys()),unchanged=len(parts)-len(added)-len(changed),
    red_floor_uncovered_after_1mm_m2=missing,yellow_dimensions=bbox(parts[yellow]),rails=newrail,steps=new_stairs,stairs_previous=old_stairs,existing_rail_parts_compared=len(pre.keys()&post.keys()),existing_rail_lost_contact=lost,offline=True))
print('read back',len(parts),'added',len(added),'changed',len(changed),'removed',len(removed))

