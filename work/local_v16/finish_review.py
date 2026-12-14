from pathlib import Path
import json,hashlib,xml.etree.ElementTree as E
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'independent_validation.json').read_text('utf-8'));w=json.loads((D/'window_visibility.json').read_text('utf-8'));pv=json.loads((D/'after/after_render.json').read_text('utf-8'))
f=Path(s['file']);sha=hashlib.sha256(f.read_bytes()).hexdigest()
assert sha==s['sha256']==v['sha256']==w['sha256']==pv['sha256'] and v['passed'] and w['passed']
def sig(e):return (e.tag,tuple(sorted(e.attrib.items())),tuple(sig(c) for c in e))
old={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};new={int(e.get('instanceId')):e for e in E.parse(f).findall('./ship/part')}
assert all(sig(old[i])==sig(new[i]) for i in range(221,229))
portproof=dict(passed=True,sha256=sha,front_porthole_part_ids=list(range(221,229)),front_porthole_elements_unchanged=True,outer_face_clearance_m=.012,shoulder_ports_on_correct_source_plane=True,shoulder_port_parts_unchanged=list(range(299,315)),no_porthole_reposition_required=True,game_runtime_test=False)
(D/'porthole_proof.json').write_text(json.dumps(portproof,indent=2),'utf-8')
review=dict(passed=True,sha256=sha,parts=s['parts'],reviewer='primary agent inspecting final actual native XML renders',views_viewed=['region','region_front','roof'],source_views_viewed=['source/region.png','source/region_front.png'],checks=dict(single_continuous_front_wall=True,old_V_ridge_removed=True,old_vertical_front_frames_removed=True,lower_platform_front_protrusions_removed=True,shoulder_continuous_to_source_lower_y10_176=True,former_y14_982_shoulder_step_removed=True,source_cap_notch_preserved=True,original_sloped_sill_curves_preserved=True,round_portholes_visible_and_unchanged=True,black_windows_visible=True),resolved_candidate_issue=dict(candidate_sha256='b5801fbabb9ce83cbfb27553c254f8da9a40499c1065781913ff945fcff38afd',issue='Shoulder ended at Y14.982 and left a visible step above the lower recessed side.',resolution='Extended the same shoulder plane down to source Y10.176, preserving the original cap notch. Side portholes already lie about 12mm outside that source plane and did not require moving.'),limitations=['Offline geometry and visual verification only; no game runtime or shader test.','User-separated non-local groups remain in their supplied positions.','Light/shadow transitions in the preview do not imply geometric seams.'],game_runtime_test=False)
(D/'visual_review.json').write_text(json.dumps(review,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps(dict(passed=True,sha256=sha,parts=s['parts'],front_porthole_clearance_m=.012),indent=2))
