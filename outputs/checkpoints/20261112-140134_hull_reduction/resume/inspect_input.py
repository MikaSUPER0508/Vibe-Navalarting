from pathlib import Path
import sys,shutil,json,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import native_io as N
D=Path(__file__).parent
S=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/HMS St Vincent V13 - Completed Hull and Save1 Bow.na')
D.mkdir(parents=True,exist_ok=True)
P=D/'input.na'
if not P.exists():shutil.copy2(S,P)
root=E.parse(P);parts=root.findall('./ship/part')
groups=root.findall('./ship/partGroups/group');membership=collections.defaultdict(list)
for j,g in enumerate(groups):
 for i in g.get('ids','').split(','):
  if i:membership[int(i)].append(j)
rows=[]
for e in parts:
 row=dict(i=int(e.get('instanceId')),id=e.get('id'),physics=e.get('ignorePhysics','false'),color=e.find('color').attrib if e.find('color') is not None else {},groups=membership[int(e.get('instanceId'))])
 if e.get('id')=='701':
  try:
   v=N.read701(e);uv=np.unique(np.round(v,5),axis=0)
   row.update(nv=len(uv),lo=v.min(0).tolist(),hi=v.max(0).tolist(),v=v.tolist(),volume=N.volume(v))
  except AssertionError:row['rotated']=True
 rows.append(row)
report=dict(file=str(S),sha256=hashlib.sha256(P.read_bytes()).hexdigest(),parts=len(parts),types=dict(collections.Counter(e.get('id') for e in parts)),groups=[g.attrib for g in groups],vertex_counts=dict(collections.Counter(p.get('nv') for p in rows if p['id']=='701')),colors=collections.Counter(str(p['color']) for p in rows).most_common(),rotated701=sum(p.get('rotated',False) for p in rows))
(D/'inventory.json').write_text(json.dumps(rows,indent=2),'utf-8')
(D/'input_summary.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
short={k:v for k,v in report.items() if k!='groups'};short['groups']=[{k:v for k,v in g.items() if k!='ids'}|{'members':len(g.get('ids','').split(','))} for g in report['groups']]
print(json.dumps(short,ensure_ascii=False,indent=2))
