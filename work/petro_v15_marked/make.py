from base import *
from systems import deck_skin,waves,external,frames
from floors import do_floors
from check_and_snap import vertices_701,snap_plan,write_world,valid_adjustment
from collections import defaultdict
source_obj=report['sources']['historical_obj']
assert sha(source_obj['path'])==source_obj['sha256']
class Editor(Edit):
    def __init__(self):
        self.root,self.by=load(snap);self.ship=self.root.find('ship');self.next_id=max(self.by)+1
        self.original_groups=groups(self.root);self.group_add=defaultdict(list);self.removed={};self.changed={};self.added={}
e=Editor()
d=deck_skin()
w=waves(e,d);print('wave',len(w['interior']),flush=True)
r=external(e,d);print('rail',len(r['runs']),flush=True)
h=frames(e);print('frames',[(x['funnel'],x['radials'],x['lip_fit_max']) for x in h],flush=True)
floors,allowed=do_floors(e);print('floors',len(floors),flush=True)
# Scan all actual 701 shared edges. Apply a junction atomically only inside the
# edited wall set. Existing exterior, circular guards, paint references and
# paired floor faces have their own imposed alignment.
allowed={j for f in floors for j in f['lowered_walls']}
ids,v=vertices_701(e.by)
aft,plan=snap_plan(ids,v,e.by)
targets=v.copy();indexes={i:j for j,i in enumerate(ids)};moved=[]
for junc in plan['snap_vertices']:
    if all(i in allowed for i,k in junc['part_nodes']):
        for i,k in junc['part_nodes']:targets[indexes[i],k]=junc['position']
        moved.append(junc)
for i in allowed:
    k=indexes[i]
    if np.max(abs(targets[k]-v[k]))>1e-9:
        assert valid_adjustment(v[k],targets[k])
        write_world(e.by[i],targets[k],v[k])
info=e.finish(WD/'candidate.na')
info.update(previous_count=len(by),source=str(live),source_sha256=sha(snap),obj=source_obj,floors=floors,waves=w,frames=h,rails=r,tolerance=.001,snap=dict(scanned_701=len(ids),eligible_shared_edges=plan['eligible_shared_edges'],accepted_welds=len(moved),max_movement_mm=float(np.linalg.norm(targets-v,axis=2).max()*1000),kept_in_frozen_or_layered_regions=plan['snapped_clusters']-len(moved)))
js('build.json',info)
print('final',info['previous_count'],info['updated_count'],info['candidate_sha256'],info['snap'])

