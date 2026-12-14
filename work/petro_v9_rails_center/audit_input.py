from pathlib import Path
import sys,json,hashlib,shutil,collections,xml.etree.ElementTree as E,numpy as np
D=Path(__file__).parent;D.mkdir(exist_ok=True);saves=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves');live=saves/'Petropavlovsk_V8_Soft_Bow_Anchor.na';reference=D.parent/'petro_v8_tip_anchor'/'candidate.na'
if not (D/'input.na').exists():shutil.copy2(live,D/'input.na')
base=E.parse(D/'input.na');parts={int(e.get('instanceId')):e for e in base.findall('./ship/part')};old={int(e.get('instanceId')):e for e in E.parse(reference).findall('./ship/part')};changed=[]
def fields(e):return {(n.tag,k):v for n in e.iter() for k,v in n.attrib.items()}
for i in set(parts)&set(old):
 a,b=fields(old[i]),fields(parts[i]);delta=0.;text=[]
 for k in set(a)|set(b):
  x,y=a.get(k),b.get(k)
  if x==y:continue
  try:delta=max(delta,abs(float(x)-float(y)))
  except (ValueError,TypeError):text.append([list(k),x,y])
 if delta>.001 or text:changed.append(dict(id=i,numeric_delta=delta,text=text))
res=dict(parts=len(parts),types=dict(collections.Counter(e.get('id') for e in parts.values())),added=sorted(set(parts)-set(old)),deleted=sorted(set(old)-set(parts)),changed=changed,input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),live_sha256=hashlib.sha256(live.read_bytes()).hexdigest(),groups=[])
for g in base.findall('./ship/partGroups/group'):
 ids=[int(i) for i in g.get('ids').split(',') if i and int(i) in parts];positions=np.array([[float(parts[i].find('position').get(a)) for a in 'xyz'] for i in ids]);res['groups'].append(dict(name=g.get('name'),count=len(ids),position_bounds=[positions.min(0).tolist(),positions.max(0).tolist()] if len(ids) else None))
(D/'input_audit.json').write_text(json.dumps(res,ensure_ascii=False,indent=2),'utf8');print(json.dumps(res,ensure_ascii=True,indent=2))
for path in sorted(saves.glob('*St Vincent*.na')):
 r=E.parse(path);pp=r.findall('./ship/part');counts=collections.Counter(e.get('id') for e in pp);extra={k:v for k,v in counts.items() if k not in ['0','701']}
 if extra:print('St Vincent native types',path.name,len(pp),extra)
