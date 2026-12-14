from pathlib import Path
import sys,json,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
import source as S
input_root=E.parse(D/'input.na');output_root=E.parse(D/'candidate.na');base={int(e.get('instanceId')):e for e in input_root.findall('./ship/part')};current={int(e.get('instanceId')):e for e in output_root.findall('./ship/part')};meta=json.loads((D/'parts.json').read_text('utf8'));old=json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'));old_ids={p['instanceId'] for p in old};report=json.loads((D/'build_report.json').read_text('utf8'));audit=json.loads((D/'mesh_audit.json').read_text('utf8'));render=json.loads((D/'previews'/'hull_render.json').read_text('utf8'));digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def signature(e):return [(n.tag,sorted(n.attrib.items())) for n in e.iter()]
unrelated=set(base)-old_ids
assert unrelated<=set(current)
assert all(signature(base[i])==signature(current[i]) for i in unrelated)
cap=[p['instanceId'] for p in old if N.read701(base[p['instanceId']])[:,2].min()<-110.]
assert all(i in current and signature(base[i])==signature(current[i]) for i in cap)
assert 1831 not in current
assert all(i in current and signature(base[i])==signature(current[i]) for i in [0,1931,1932])
shaft_group=next(g for g in input_root.findall('./ship/partGroups/group') if g.get('name')=='Propulsion shafts and supports');shafts={int(i) for i in shaft_group.get('ids').split(',') if i}
assert all(signature(base[i])==signature(current[i]) for i in shafts)
assert len(current)==len(output_root.findall('./ship/part'))<=3000
newids={p['instanceId'] for p in meta};volumes=[];geometry_error=0.
for p in meta:
 e=current[p['instanceId']];v=N.read701(e);volumes.append(N.volume(v));assert N.volume(v)>1e-9
 assert np.isfinite(v).all() and e.get('id')=='701'
 for k in range(0,8,2):assert np.max(abs(v[k]*[-1,1,1]-v[k+1]))<1e-7 or p['group']=='Deck perimeter' or (p['group']=='Single main deck' and p.get('side'))
 if p['group'] in ['Hull above waterline','Deck perimeter']:assert e.find('color').get('hex')=='687C88'
 if p['group']=='Single main deck':assert e.find('color').get('hex')=='675B4A' and e.find('color').get('deckType')=='Wooden'
for g in output_root.findall('./ship/partGroups/group'):
 ids=[int(i) for i in g.get('ids').split(',') if i];assert set(ids)<=set(current);assert int(g.get('primary')) in ids
assert not audit['folds'];assert not audit['new_scope_seams_over_2mm']
assert render['sha256']==digest(D/'candidate.na')==report['sha256']
assert sum(p.get('anchor_center',False) for p in meta)==1
main=[p for p in meta if p['group']=='Hull above waterline' and p['zone']=='source_layers' and p.get('station',[0])[0]>=0 and p.get('station',[0,0])[1]<=76]
anchor=[p for p in meta if p['zone']=='simple_anchor']
# Measure the actual output against the original outside the deliberately
# simplified pocket and the retained aft transition. Underwater fitting is
# allowed to be coarser than the visible above-water side.
errors=collections.defaultdict(list)
for p in meta:
 if p['zone'] in ['deck','aft_join','simple_anchor'] or p.get('station',[0])[0]<-68:continue
 e=current[p['instanceId']];v=N.read701(e);faces=N.F[[6,7]] if v[[0,2,4,6],0].mean()>0 else N.F[[4,5]]
 for t in v[faces]:
  if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))<.001:continue
  for weights in [[1/3]*3,[.6,.2,.2],[.2,.6,.2],[.2,.2,.6]]:
   x,y,z=np.array(weights)@t
   if 101.5<z<108.1:continue
   try:bot,top,_=S.section(float(z))
   except ValueError:continue
   if not bot+.01<y<top-.01:continue
   errors['above' if y>=1.4 else 'under_and_waterline'].append(abs(x-S.width(y,z)))
out=dict(passed=True,parts=len(current),original_input_parts=len(base),unchanged_hardware_and_user_parts=len(unrelated),propulsion_parts_preserved=len(shafts),accepted_stern_cap_parts_preserved=len(cap),chine_parts_softened=len(report['softened_chine_ids']),new_hull_parts=report['new_hull_parts'],new_deck_parts=report['deck_parts'],anchor_pocket_parts=len(anchor),one_piece_anchor_central_deck=True,main_forward_side_panels=len(main),new_scope_seams_over_2mm=0,new_scope_max_native_quad_warp_degrees=audit['new_scope_worst_warp'][0]['angle'],minimum_new_part_volume=float(min(volumes)),geometry_from_actual_XML=True,render_matches_actual_output=True,source_obj_sha256=digest(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗船体.obj'),input_sha256=digest(D/'input.na'),output_sha256=digest(D/'candidate.na'),sampled_source_width_error_m={k:dict(samples=len(a),median=float(np.median(a)),p95=float(np.percentile(a,95)),max=float(max(a))) for k,a in errors.items()},game_runtime_test=False,notes=['The source pocket and bow-tip ring are intentionally simplified per user instructions.','Only the requested aft chine and the forward repair join are adjusted; accepted aft cap parts are unchanged.','Native 701 face normals are reproduced per game side; three preserved mod turret meshes are unavailable to the offline renderer.','Existing overlapping projected edges in the preserved original stern are excluded from the new repair seam acceptance.'])
(D/'validation.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps(out,ensure_ascii=True,indent=2))
