from pathlib import Path
import json,shutil,hashlib,xml.etree.ElementTree as E,numpy as np,sys
D=Path(__file__).parent;live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V7_OBJ_SeamRepair.na');ref=D.parent/'petro_v7_obj_loft'/'candidate.na';D.mkdir(exist_ok=True)
if not (D/'input.na').exists():shutil.copy2(live,D/'input.na')
a={int(p.get('instanceId')):p for p in E.parse(ref).findall('./ship/part')};b={int(p.get('instanceId')):p for p in E.parse(D/'input.na').findall('./ship/part')};changes=[]
def flat(e):return {(n.tag,k):v for n in e.iter() for k,v in n.attrib.items()}
for i in set(a)&set(b):
 aa,bb=flat(a[i]),flat(b[i]);numeric=0;fields=[]
 for k in set(aa)|set(bb):
  x,y=aa.get(k),bb.get(k)
  if x==y:continue
  try:numeric=max(numeric,abs(float(x)-float(y)))
  except (ValueError,TypeError):fields.append([list(k),x,y])
 if fields or numeric>.001:changes.append(dict(id=i,maximum_numeric_change=numeric,fields=fields))
sys.path.insert(0,str(D.parent/'tools'));import native_io as N
meta=json.loads((D.parent/'petro_v7_obj_loft'/'parts.json').read_text('utf8'));anchor=[p for p in meta if p['zone']=='simple_anchor'];tip=[p for p in meta if p['zone']=='diagonal_bow' and p['station'][0]>=.875];res=dict(parts=len(b),added=sorted(set(b)-set(a)),deleted=sorted(set(a)-set(b)),changed=changes,input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),live_sha256=hashlib.sha256(live.read_bytes()).hexdigest(),anchor_ids=[p['instanceId'] for p in anchor],tip_ids=[p['instanceId'] for p in tip])
(D/'input_audit.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),'utf8');print(json.dumps(res,ensure_ascii=True,indent=2))
for p in anchor+tip:
 if p['instanceId'] not in b:continue
 v=N.read701(b[p['instanceId']]);print(p['instanceId'],p['zone'],p.get('bow_level'),np.round(v.min(0),4),np.round(v.max(0),4),p.get('native_triangle'))
