from verify16 import *
from contact_checks import aperture_probe
before=rail_support(by,ng0)
after=rail_support(nb,ng1)
lost={}
for i in before.keys()&after.keys():
    gaps=zip(before[i]['foot_gap_mm'],after[i]['foot_gap_mm'])
    broken=sum(a is not None and a<=1 and (b is None or b>1) for a,b in gaps)
    if broken:lost[i]=broken
assert not lost,lost
previous_openings=aperture_probe(ng0)
# The two 10.8255 passages now land on the 8.5855 finished surface.
# When checking overhead clearance, exclude only the single landing plane.
landing_geo={}
for i,(v,f) in ng1.items():
    landing_faces=np.all(np.abs(v[f][:,:,1]-8.5855)<.00001,axis=1)
    landing_geo[i]=(v,f[~landing_faces]) if len(f) and np.any(landing_faces) else (v,f)
updated_openings=aperture_probe(landing_geo)
opening_summary=[dict(y=a['y'],samples=a['count'],clear_before=a['open_samples'],clear_after=b['open_samples']) for a,b in zip(previous_openings,updated_openings)]
assert all(s['clear_after']>=s['clear_before'] for s in opening_summary),opening_summary
joins=[]
for y in (28.8255,33.1395):
    nodes=[(s['id'],np.array([s['a'],s['b']])) for s in B['walls'] if s['tier']==y and s['action']=='low_rail']
    for k,(i,p) in enumerate(nodes):
        for j,q in nodes[k+1:]:
            dist=float(cdist(p,q).min())
            if dist<.065:joins.append(dict(ids=[i,j],gap_m=dist))
assert len(joins)==14 and max(s['gap_m'] for s in joins)<.001,joins
f=next(s for s in B['floors'] if s['y']==8.5755)
funnel_ids=[i for i in by if tags.get(str(i))=='funnel_front_barrel']
shell=closed([footprint(by[i]) for i in funnel_ids])
before_surface=closed([flat_top(by[i],8.6255) for _,i in f['old_pairs']])
after_surface=closed([flat_top(nb[i],8.5855) for i in f['finish']])
assert shell.difference(after_surface.buffer(.001)).area<1e-7
v15=json.loads((V15/'build.json').read_text('utf8'))
wave_ids=sorted({110,508,104,72,111,107,*range(16513,16519),*[s['id'] for s in v15['waves']['interior']]})
assert all(canon(by[i])==canon(nb[i]) for i in wave_ids+funnel_ids),wave_ids
assert canon(by[96])==canon(nb[96]) and color(nb[657])==color(by[657])=='503435'
assert not (orig.keys()-by.keys())&nb.keys()
v=json.loads((D/'validation.json').read_text('utf8'))
assert v['sha256']==sha(candidate)
assert all(s['slab_into_foundation_m2']<.00003 and s['finish_without_base_m2']<.00003 for s in v['floors'])
assert len(v['stairs_after'])==13 and all(not s['obstructions'] for s in v['stairs_after'])
assert len(v['marked_rails'])==16 and all(abs(s['height']-1)<.001 and s['overhang']==0 for s in v['marked_rails'])
proof=dict(sha256=sha(candidate),tolerance_m=.001,existing_rails_checked=len(before.keys()&after.keys()),lost_contacts=lost,existing_openings=opening_summary,low_rail_joins=joins,
    funnel=dict(instances=funnel_ids,footprint_m2=shell.area,painted_area_before_m2=shell.intersection(before_surface).area,painted_area_after_m2=shell.intersection(after_surface).area),
    original_breakwater_instances=wave_ids,v15_user_removed=sorted(orig.keys()-by.keys()),
    local_geometry_only=True,in_game_tested=False)
dump('release_checks.json',proof)
print('passed',proof)

