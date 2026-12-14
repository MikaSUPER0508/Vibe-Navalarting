from build_funnels import *
from orientation import forward_score
def vec(p,tag):
    return np.array([float(p.find(tag).get(k)) for k in 'xyz'])
def vertices(p):
    if p.get('id') in ('701','0'):return mesh(p)[0]
    return stock[p.get('id')].reshape(-1,3)*vec(p,'scale')@rotation(p.find('rotation')).T+vec(p,'position')
def footprint(p):
    return MultiPoint(vertices(p)[:,[0,2]]).convex_hull
report=[]
for name,shape,ids in floor_tests:
    outlines=[footprint(fparts[i]) for i in ids]
    u=union_all(outlines,grid_size=.00001)
    report.append(dict(name=name,parts=len(ids),coverage_difference_m2=u.symmetric_difference(shape).area,exterior_max_m=shape.boundary.hausdorff_distance(u.boundary),overlap_m2=max(0,sum(x.area for x in outlines)-u.area)))
vents=[p for i,p in fparts.items() if p.get('id')=='1148' and 43000<=i<=43328]
stockpts=stock['1148'].reshape(-1,3)
ring=stockpts[(stockpts[:,1]>.45)&(np.linalg.norm(stockpts[:,[0,2]],axis=1)<.47)]
holes=[MultiPoint((ring*vec(p,'scale')@rotation(p.find('rotation')).T+vec(p,'position'))[:,[0,2]]).convex_hull for p in vents]
shell=union_all([footprint(fparts[i]) for i in changed_shell],grid_size=.00001)
intrusion=max(a.intersection(shell).area for a in holes)
forward=min(forward_score(mesh(fparts[i])[0])[0] for i in new_ids+changed_shell if fparts[i].get('id')=='701')
gaps=min(forward_score(mesh(fparts[i])[0])[1] for i in new_ids+changed_shell if fparts[i].get('id')=='701')
badvol=[i for i in new_ids+changed_shell if fparts[i].get('id') in ('0','701') and volume(*mesh(fparts[i]))<=1e-9]
assert forward>0 and gaps>0 and not badvol and intrusion<.0001
original={int(p.get('instanceId')):p for p in ET.parse(BASE).find('ship').findall('part')}
from collections import defaultdict
joints=defaultdict(list)
for i in changed_shell:
    base=mesh(original[i])[0];ref=base[base[:,1]>23.0]
    actual=vertices(fparts[i]);top=actual[actual[:,1]>23.0]
    for v in ref:
        d=np.linalg.norm(top[:,[0,2]]-v[[0,2]],axis=1);q=top[d.argmin()]
        joints[tuple(np.round(v[[0,2]],4))].append(q)
seam=0
for group in joints.values():
    if len(group)<2:continue
    a=np.array(group);seam=max(seam,np.linalg.norm(a[:,None]-a[None,:],axis=2).max())
assert seam<.001
for g in final.findall('partGroups/group'):
    members=g.get('ids').split(',');assert len(members)==len(set(members)) and all(int(i) in fparts for i in members)
result.update(floors=report,vent_bores=len(holes),max_bore_overlap_m2=intrusion,edited_cowl_seam_m=seam,minimum_701_forward_normal=forward,minimum_701_front_separation_m=gaps,game_load_checked=False)
REPORT.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print('floor errors',[(r['name'],round(r['exterior_max_m'],5))for r in report])
print('vent obstruction',intrusion,'701 forward',forward,'cowl seam',seam)
