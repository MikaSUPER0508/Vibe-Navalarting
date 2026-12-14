from pathlib import Path
import sys,json,copy,shutil,hashlib,xml.etree.ElementTree as E,collections,numpy as np
D=Path(__file__).parent;D.mkdir(exist_ok=True);live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V9_Railings_Centered.na');asset=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts\五角星_原生5件\五角星_原生5件.napart');digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
if not (D/'input.na').exists():
 shutil.copy2(live,D/'input.na');shutil.copy2(asset,D/'star.napart');(D/'input_sources.json').write_text(json.dumps(dict(ship=dict(path=str(live),sha256=digest(live)),star=dict(path=str(asset),sha256=digest(asset))),ensure_ascii=False,indent=2),'utf8')
ref=D.parent/'petro_v9_rails_center'/'candidate.na';R=E.parse(D/'input.na');B={int(e.get('instanceId')):e for e in E.parse(ref).findall('./ship/part')};C={int(e.get('instanceId')):e for e in R.findall('./ship/part')};changes=[];star_candidates=[]
def flat(e):return {(n.tag,k):v for n in e.iter() for k,v in n.attrib.items()}
for i in set(B)&set(C):
 a,b=flat(B[i]),flat(C[i]);numeric=0.;fields=[]
 for key in set(a)|set(b):
  x,y=a.get(key),b.get(key)
  if x==y:continue
  try:numeric=max(numeric,abs(float(x)-float(y)))
  except (ValueError,TypeError):fields.append([list(key),x,y])
 if numeric>.001 or fields:changes.append(dict(id=i,maximum_numeric_change=numeric,fields=fields))
for i,e in C.items():
 color=e.find('color');hex=color.get('hex','').upper() if color is not None else ''
 if hex in ['FF0000','FE0000','FD0000'] or e.get('isCustomPart') or '五角星' in e.get('partName','') or i not in B:
  star_candidates.append(dict(instanceId=i,type=e.get('id'),attributes=e.attrib,position=e.find('position').attrib if e.find('position') is not None else None,rotation=e.find('rotation').attrib if e.find('rotation') is not None else None,scale=e.find('scale').attrib if e.find('scale') is not None else None,color=color.attrib if color is not None else None,other_children=[dict(tag=n.tag,attributes=n.attrib) for n in e if n.tag not in ['vertexData','position','rotation','scale','color','armor']]))
report=dict(parts=len(C),types=dict(collections.Counter(e.get('id') for e in C.values())),added=sorted(set(C)-set(B)),deleted=sorted(set(B)-set(C)),changed=changes,star_candidates=star_candidates,ship_sha256=digest(D/'input.na'),asset_sha256=digest(D/'star.napart'),groups=[dict(name=g.get('name'),count=len(g.get('ids','').split(','))) for g in R.findall('./ship/partGroups/group')]);(D/'input_audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps(report,ensure_ascii=True,indent=2))
