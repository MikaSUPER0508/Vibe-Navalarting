from pathlib import Path
import sys,copy,json,collections,hashlib,shutil,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;ROOT=D.parents[1];sys.path.insert(0,str(D.parent/'tools'));sys.path.insert(0,str(D.parent/'shaft_20261114'))
import native_io as N
from native_geometry import mesh
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V3_OBJ_Hull.na')
if (D/'input.na').exists() and hashlib.sha256(live.read_bytes()).hexdigest()!=hashlib.sha256((D/'input.na').read_bytes()).hexdigest():
 shutil.copy2(D/'input.na',D/('input_previous_'+hashlib.sha256((D/'input.na').read_bytes()).hexdigest()[:8]+'.na'))
shutil.copy2(live,D/'input.na')
oldfile=D.parent/'petro_v3_fair_ends'/'candidate.na';old={int(e.get('instanceId')):e for e in E.parse(oldfile).findall('./ship/part')};root=E.parse(D/'input.na');new={int(e.get('instanceId')):e for e in root.findall('./ship/part')};meta={p['instanceId']:p for p in json.loads((D.parent/'petro_v3_fair_ends'/'parts.json').read_text('utf8'))}
def canonical(e):return (e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(canonical(c) for c in e))
changed=[];red=[];green=[];blue=[];numeric=[]
for i,e in new.items():
 c=e.find('color');color=c.get('hex','') if c is not None else '';p=meta.get(i,{});data=mesh(e)
 if data is not None:
  v,f=data;bounds=[v.min(0).tolist(),v.max(0).tolist()]
 else:bounds=None
 if i not in old:changed.append(dict(id=i,new=True,color=color,bounds=bounds));continue
 if canonical(e)!=canonical(old[i]):
  diff=[n.tag for n in e if old[i].find(n.tag) is None or canonical(n)!=canonical(old[i].find(n.tag))]
  item=dict(id=i,diff=diff,color=color,old_color=old[i].find('color').get('hex'),bounds=bounds,label=p.get('label'),group=p.get('group'),source_panel=p.get('source_panel'))
  changed.append(item)
  diffs={}
  for tag in diff:
   a=e.find(tag);b=old[i].find(tag);delta=[]
   for key,value in a.attrib.items():
    try:delta.append(abs(float(value)-float(b.get(key,value))))
    except:pass
   diffs[tag]=max(delta,default=0)
  if max(diffs.values(),default=0)>.0001:numeric.append(dict(id=i,diffs=diffs))
  try:rgb=tuple(int(color[j:j+2],16) for j in [0,2,4])
  except:rgb=(0,0,0)
  if rgb[0]>=250 and rgb[1]<12 and rgb[2]<12:red.append(item)
  if rgb[1]>=250 and rgb[0]<12 and rgb[2]<12:green.append(item)
  if rgb[2]>=250 and rgb[0]<12 and rgb[1]<12:blue.append(item)
out=dict(input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),old_sha256=hashlib.sha256(oldfile.read_bytes()).hexdigest(),old_parts=len(old),parts=len(new),changed=changed,red=red,green=green,blue=blue,numeric_changes=numeric,deleted=sorted(old.keys()-new.keys()),palette=dict(collections.Counter(e.find('color').get('hex') for e in new.values())))
(D/'input_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
print(json.dumps({k:v for k,v in out.items() if k not in ['palette','changed','red','green','blue','numeric_changes']},ensure_ascii=False,indent=2));print('changed',len(changed),'red',len(red),'green',len(green),'blue',len(blue),'numeric',numeric[:30]);print('red',[(p['id'],p['bounds']) for p in red]);print('green ids',[p['id'] for p in green]);print('blue',[(p['id'],p['bounds']) for p in blue]);print('palette',out['palette'])
