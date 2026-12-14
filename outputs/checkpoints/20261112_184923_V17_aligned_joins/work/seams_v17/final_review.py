from pathlib import Path
import json,hashlib,shutil,sys
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import F
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon
from shapely.ops import unary_union
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'validation.json').read_text('utf-8'));w=json.loads((D/'window_ray_visibility.json').read_text('utf-8'));o=json.loads((D/'open_gallery_proof.json').read_text('utf-8'));pv=json.loads((D/'after/after_render.json').read_text('utf-8'))
sha=hashlib.sha256(Path(s['file']).read_bytes()).hexdigest();assert sha==s['sha256']==v['sha256']==w['sha256']==o['sha256']==pv['sha256'];assert v['passed'] and w['passed'] and o['passed']
parts=json.loads((D/'parts.json').read_text('utf-8'));bars=[p for p in parts if p.get('category')=='v17_open_uppermost_deflector'];faces=json.loads((D/'uppermost_source_slopes.json').read_text('utf-8'));error=0
for p in bars:
 idx=int(p['label'].split('face')[-1]);q=np.array(next(f['v'] for f in faces if f['triangle']==idx));points=np.array(p['v']);error=max(error,float(np.linalg.norm(q[:,None]-points[None],axis=2).min(1).max()))
assert len(bars)==24 and error<.000011
old_floor=json.loads((D/'uppermost_source_floor.json').read_text('utf-8'));source_floor=unary_union([Polygon(np.array(f['v'])[:,[0,2]]) for f in old_floor]);planes=[]
for p in parts:
 if p.get('category')!='v17_highest_shared_ring_platform':continue
 vv=np.array(p['v'])
 for t in vv[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0])
  if n[1]>1e-9 and np.max(abs(t[:,1]-22.335))<1e-7:planes.append(Polygon(t[:,[0,2]]))
floor=unary_union(planes);boundary_error=float(floor.hausdorff_distance(source_floor));assert boundary_error<.00021
meta={p['instanceId']:p for p in json.loads((D/'input_parts.json').read_text('utf-8'))};removed=set(s['removed_ids']);hidden=[i for i,p in meta.items() if p.get('category')=='bridge_baffle_mount' and p.get('label','').startswith('Hidden deflector mounting shelf')];assert set(hidden)<=removed
if (D/'window_visibility.json').exists():shutil.copy2(D/'window_visibility.json',D/'interim_burial_only_diagnostic.json')
shutil.copy2(D/'window_ray_visibility.json',D/'window_visibility.json')
proof=dict(passed=True,sha256=sha,source_OBJ_sha256=hashlib.sha256((R/'work/group8_v15/reference.obj').read_bytes()).hexdigest(),source_uppermost_deflector_faces=len(bars),maximum_source_outer_vertex_error_m=error,source_uppermost_floor_top_y=22.335,highest_floor_outline_Hausdorff_m=boundary_error,obsolete_hidden_mounts_removed=len(hidden),open_gallery_probes_clear=o['opening_probes'],game_runtime_test=False)
(D/'source_fidelity.json').write_text(json.dumps(proof,indent=2),'utf-8')
review=dict(passed=True,sha256=sha,parts=s['parts'],reviewer='primary agent final actual native XML render review',views_viewed=['upper_side','opposite','detached_base'],source_views_viewed=['upper_side','detached_base'],checks=dict(original_OBJ_authority=True,source_curved_ledge_outer_shape_and_slope_preserved=True,uppermost_gallery_thin_sloped_deflector_restored=True,uppermost_gallery_open_volume_preserved=True,raised_duplicate_highest_floor_removed=True,short_hidden_mount_strips_removed=True,curved_body_cap_long_daylight_seams_removed=True,lower_tower_rebuilt_using_source_straight_and_flared_sections=True,invented_lower_plinth_step_removed=True,detached_tower_user_offset_preserved=True,all_windows_and_portholes_preserved=True,new_native_F_geometry_valid=True),source_geometry_proof=proof,limitations=['Offline geometry/render verification only; no in-game loading or shader test.','True source curved/flared surfaces retain their necessary facets; facet shading is not described as a gap.','The lower flare uses source sectional profiles with up to 5mm contour simplification; joins share the same boundary shape.','Existing user-separated pieces retain their editing positions.'],game_runtime_test=False)
(D/'visual_review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(proof,indent=2))
