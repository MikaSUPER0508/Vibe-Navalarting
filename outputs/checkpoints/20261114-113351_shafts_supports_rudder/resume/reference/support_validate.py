from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;sys.path.insert(0,str(D.parent));import native_geometry as G
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
m=json.loads((D/'support_metadata.json').read_text('utf-8'));parts={int(e.get('instanceId')):e for e in E.parse(D/'support_additions.xml').getroot()}
assert len(parts)==16 and all(e.get('id')=='0' for e in parts.values())
geometry={i:G.mesh(e) for i,e in parts.items()};minvol=min(G.volume(v,f) for v,f in geometry.values());assert minvol>0
mirror_error=0.;minimum_overlap=1e9;maximum_axis_misalignment=0.
for family in ['outer','inner']:
 for kind in ['inboard','upper']:
  a=next(q for q in m['legs'] if q['family']==family and q['leg']==kind and q['side']==-1)
  b=next(q for q in m['legs'] if q['family']==family and q['leg']==kind and q['side']==1)
  for i,j in zip(a['ids'],b['ids']):
   av=geometry[i][0]*np.array([-1,1,1]);bv=geometry[j][0];err=np.linalg.norm(av[:,None,:]-bv[None,:,:],axis=2).min(1).max();mirror_error=max(mirror_error,float(err))
for q in m['legs']:
 i,j=q['ids'];first=geometry[i][0];second=geometry[j][0];c1=first[:24].mean(0);c2=second[24:48].mean(0);axis=np.array(q['span_direction']);delta=c1-c2
 overlap=float(delta@axis);off=float(np.linalg.norm(delta-axis*overlap));minimum_overlap=min(minimum_overlap,overlap);maximum_axis_misalignment=max(maximum_axis_misalignment,off)
 assert overlap>.01498 and off<2e-5,(q['family'],q['leg'],q['side'],overlap,off)
 assert q['actual_sleeve_maximum_base_cap_outside_distance_m']<0.001
 assert q['actual_hull_minimum_root_cap_embedding_m']>.075
 assert q['color']=='4D2826' and q['gloss']==30
assert mirror_error<2e-5,mirror_error
out=dict(passed=True,support_xml_sha256=sha(D/'support_additions.xml'),support_metadata_sha256=sha(D/'support_metadata.json'),parts=16,all_native0=True,total_shafts_plus_supports=36,maximum_mirror_surface_distance_m=mirror_error,minimum_actual_middle_overlap_m=minimum_overlap,maximum_actual_centerline_misalignment_m=maximum_axis_misalignment,minimum_actual_native_volume_m3=minvol,minimum_hull_root_cap_embedding_m=min(q['actual_hull_minimum_root_cap_embedding_m'] for q in m['legs']),maximum_sleeve_base_cap_outside_distance_m=max(q['actual_sleeve_maximum_base_cap_outside_distance_m'] for q in m['legs']),manual_preview_review=['supports_bottom.png','supports_underside_angle.png'],game_runtime_test=False)
(D/'support_validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
