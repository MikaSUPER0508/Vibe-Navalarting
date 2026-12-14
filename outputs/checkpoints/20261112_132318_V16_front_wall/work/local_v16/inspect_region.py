from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701
meta={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf-8'))}
rows=[]
for e in E.parse(D/'input.na').findall('./ship/part'):
 i=int(e.get('instanceId'));p=meta.get(i,{})
 if e.get('id')=='701':v=read701(e)
 else:
  v=np.array(p.get('v',[]))
  if not len(v):continue
 lo,hi=v.min(0),v.max(0)
 if lo[1]>17.7 or hi[1]<13.5 or lo[2]>5.5 or hi[2]<2.5 or lo[0]>7 or hi[0]<-7:continue
 rows.append(dict(id=i,cat=p.get('category'),label=p.get('label'),lo=lo.round(5).tolist(),hi=hi.round(5).tolist(),source_v9_id=p.get('source_v9_id'),source_ids=p.get('source_ids')))
(D/'region_inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
for p in rows:print(p['id'],p['cat'],p['lo'],p['hi'],p['source_v9_id'],(p['label'] or '')[:65])
views=json.loads((R/'work/group8_v15/views.json').read_text('utf-8'))
views['region']=[[12,-15,17],[0,-3,15.2],8,1600,1400]
views['region_front']=[[0,-22,15.5],[0,-3,15.5],8,1600,1400]
(D/'views.json').write_text(json.dumps(views,indent=2),'utf-8')
