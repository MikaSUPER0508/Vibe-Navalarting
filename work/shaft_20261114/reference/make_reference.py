from pathlib import Path
import json,numpy as np
D=Path(__file__).parent;r=json.loads((D/'shaft_profiles.json').read_text('utf-8'));colors=json.loads((D/'shaft_colors.json').read_text('utf-8'));out=[]
for family,f in r['families'].items():
 s=f['symmetric_positive']
 for side in [-1,1]:
  mirror=np.array([side,1,1]);axis=np.array(s['toward_bow_axis'])*mirror;front=np.array(s['thin_front_center'])*mirror;aft=np.array(s['thin_aft_center'])*mirror
  rings=[dict(center=(np.array(x['center'])*mirror).tolist(),radius=x['radius_mean']) for x in s['fairing_rings_aft_to_front']]
  endpoint=np.array(s['bare_shaft_end_at_screw_plane'])*mirror
  hubfront=np.array(s['hub_rings_aft_to_front'][-1]['center'])*mirror
  fairback=np.array(rings[0]['center']);
  color=next(c for c in colors if c['label']==family+'_thin_positive')
  faircolor=next(c for c in colors if c['label']==family+'_fairing_positive')
  out.append(dict(name=f'{family}_x{side:+}',family=family,side_x=side,toward_bow_axis=axis.tolist(),thin_front_center=front.tolist(),thin_aft_center=aft.tolist(),thin_radius=s['thin_radius_m'],thin_length=s['thin_length_m'],fairing_rings_aft_to_front=rings,original_hub_front_center=hubfront.tolist(),fairing_to_original_hub_axial_overlap_m=float((hubfront-fairback)@axis),bare_shaft_end_at_screw_plane=endpoint.tolist(),fairing_to_bare_shaft_end_length_m=float((fairback-endpoint)@axis),texture_tone_hex=color['median_hex'],fairing_texture_tone_hex=faircolor['median_hex']))
report=dict(source_obj=r['source_obj'],source_sha256=r['source_sha256'],scale=15,coordinate_system=r['axes'],shafts=out,recommended_minimum_native0_count=20,layout='4 shafts: two outer shorter and two inner longer; positive and negative X exactly mirrored',scope='No propeller blades or propeller hub body; original source pictures retain them for context only.',preview_note='Reference previews contain only original hull components63.5/455.0, so their forward ends are cut near Z=-97.4; thin outer rods extending beyond this cut are not a source-model gap.')
(D/'shaft_reference.json').write_text(json.dumps(report,indent=2),'utf-8')
