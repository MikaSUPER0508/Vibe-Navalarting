from pathlib import Path
import json,xml.etree.ElementTree as E,sys,hashlib,collections
import numpy as np
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
v=np.array([[float(k) for k in ln.split()[1:4]] for ln in (R/'work/group8_v15/reference.obj').read_text('utf-8-sig').splitlines() if ln.startswith('v ')])+[0,-5.808002,.7892512]
tree=cKDTree(v);old={p['instanceId']:p for p in json.loads((R/'work/group8_v15/previous_parts.json').read_text('utf8'))};doc=E.parse(R/'work/group8_v15/input.na');ids=set(map(int,next(g for g in doc.findall('./ship/partGroups/group') if g.get('hotkey')=='8').get('ids').split(',')))
out=[]
for cat in ['bridge_sill_outer_panel','bridge_lower_profile_baffle','bridge_sill_inner_core','bridge_v8_sill_solid']:
 qs=[];partids=[]
 for e in doc.findall('./ship/part'):
  i=int(e.get('instanceId'))
  if i not in ids or old.get(i,{}).get('category')!=cat:continue
  p=old[i];d=e.find('vertexData')
  if d is None:continue
  vv=np.array([[float(d.get(pre+a)) for a in 'xyz'] for pre in ['a','b','c','d','i','ii','iii','iv']]);vv=vv*np.array([float(e.find('scale').get(k)) for k in 'xyz'])+np.array([float(e.find('position').get(k)) for k in 'xyz']);qs.extend(vv);partids.append(i)
 q=np.array(qs);dist,_=tree.query(q);out.append(dict(category=cat,parts=len(partids),ids=partids,bounds=[q.min(0).tolist(),q.max(0).tolist()],nearest_OBJ_vertex_error_percentiles_m=np.percentile(dist,[0,50,90,100]).tolist(),vertices_under_1mm=int((dist<.001).sum()),vertices=len(q)))
(D/'obj_profile_comparison.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8');print(json.dumps(out,ensure_ascii=False,indent=2))
