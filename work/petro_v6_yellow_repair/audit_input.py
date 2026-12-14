from pathlib import Path
import json,sys,shutil,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;V5=D.parent/'petro_v5_source_repair'
sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V5_Flat_Bow.na')
digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if (D/'input.na').exists():assert digest(D/'input.na')==digest(live),'Input changed: inspect before replacing the snapshot.'
else:shutil.copy2(live,D/'input.na')
before={int(e.get('instanceId')):e for e in E.parse(V5/'candidate.na').findall('./ship/part')};current={int(e.get('instanceId')):e for e in E.parse(D/'input.na').findall('./ship/part')};meta={p['instanceId']:p for p in json.loads((V5/'parts.json').read_text('utf8'))}
def canon(e):return (e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canon(c) for c in e))
changed=[];yellow=[];numeric=[]
for i,e in current.items():
 color=e.find('color').get('hex');p=meta.get(i,{});m=mesh(e)
 info=dict(id=i,color=color,label=p.get('label'),zone=p.get('zone'),group=p.get('group'),bounds=[m[0].min(0).tolist(),m[0].max(0).tolist()] if m is not None else None)
 if i not in before:info['added']=True;changed.append(info)
 elif canon(e)!=canon(before[i]):
  info['diff']=[n.tag for n in e if before[i].find(n.tag) is None or canon(n)!=canon(before[i].find(n.tag))];changed.append(info)
  diff=[]
  for n in e:
   if n.tag not in ['vertexData','position','rotation','scale','data']:continue
   old=before[i].find(n.tag)
   for k,v in n.attrib.items():
    try:
     delta=abs(float(v)-float(old.get(k,v)))
     if delta>.00005:diff.append((n.tag,k,delta))
    except (ValueError,TypeError,AttributeError):pass
  if diff:numeric.append(dict(id=i,diff=diff))
 rgb=tuple(int(color[j:j+2],16) for j in [0,2,4])
 if rgb[0]>160 and rgb[1]>120 and rgb[2]<100 and rgb[0]>rgb[1]:yellow.append(info)
out=dict(input_sha256=digest(D/'input.na'),baseline_sha256=digest(V5/'candidate.na'),parts=len(current),old_parts=len(before),yellow=yellow,changed=changed,numeric_changes=numeric,deleted=sorted(before.keys()-current.keys()),added=sorted(current.keys()-before.keys()),palette=dict(collections.Counter(e.find('color').get('hex') for e in current.values())))
(D/'input_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print(json.dumps({k:v for k,v in out.items() if k not in ['changed','yellow','palette','numeric_changes']},ensure_ascii=False,indent=2));print('yellow',json.dumps(yellow,ensure_ascii=False));print('meaningful_numeric',[p for p in numeric if max(q[2] for q in p['diff'])>.001]);print('palette',out['palette'])
