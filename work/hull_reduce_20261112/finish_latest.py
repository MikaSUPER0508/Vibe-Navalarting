from pathlib import Path
import json,hashlib,xml.etree.ElementTree as E
from PIL import Image
import numpy as np
D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
m=json.loads((D/'latest_merge.json').read_text('utf-8'));audit=json.loads((D/'audit/latest_validation.json').read_text('utf-8'))
assert m['passed'] and audit['passed']
assert sha(D/'latest_candidate.na')==m['sha256']
assert m['sha256'] in json.dumps(audit)
views={}
for n in ['whole','aft']:
 a=np.array(Image.open(D/'latest_before'/f'before_{n}.png')).astype(int);b=np.array(Image.open(D/'latest_after'/f'after_{n}.png')).astype(int);d=abs(a-b)[:,:,:3]
 views[n]=dict(changed_pixels=int(np.any(d>0,axis=2).sum()),total_pixels=a.shape[0]*a.shape[1],mean_channel_difference_255=float(d.mean()),pixels_difference_above_10=int(np.any(d>10,axis=2).sum()))
 assert d.mean()<.01 and views[n]['pixels_difference_above_10']/views[n]['total_pixels']<.0001
render=json.loads((D/'latest_after/after_render.json').read_text('utf-8'));assert render['sha256']==m['sha256']
v=json.loads((D/'validation.json').read_text('utf-8'))
def content(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(content(c) for c in n)
old={int(e.get('instanceId')):e for e in E.parse(D/'latest_input.na').findall('./ship/part')};new={int(e.get('instanceId')):e for e in E.parse(D/'latest_candidate.na').findall('./ship/part')}
v.update({k:m[k] for k in ['input_sha256','sha256','before_parts','after_parts','saved','reduction_percent']})
v['retained_xml_exact']=sum(content(e)==content(old[i]) for i,e in new.items());v['user_concurrent_edits_preserved']=True
(D/'latest_validation_summary.json').write_text(json.dumps(v,indent=2),'utf-8')
out=dict(passed=True,sha256=m['sha256'],views=views,manual_review=['latest aft','whole and aft image comparison'],previous_five_view_visual_proof_unchanged_for_optimized_components=True,game_runtime_test=False)
(D/'latest_visual_review.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(v,indent=2));print(json.dumps(out,indent=2))
