from pathlib import Path
import json,sys,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701
P=R/'work/local_v16/input.na'
if not P.exists():P=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/HMS St Vincent V15 - Group8 OBJ Bridge No Mast.na')
M={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf8'))};rows=[]
for e in E.parse(P).findall('./ship/part'):
 i=int(e.get('instanceId'));m=M.get(i,{})
 v=read701(e) if e.get('id')=='701' else np.array(m.get('v',[]))
 if not len(v):continue
 lo,hi=v.min(0),v.max(0)
 if hi[1]<14.9 or lo[1]>17.6 or hi[2]<2.5 or lo[2]>5.0 or lo[0]>7 or hi[0]<-7:continue
 row=dict(id=i,type=e.get('id'),category=m.get('category'),label=m.get('label'),lo=lo.round(5).tolist(),hi=hi.round(5).tolist(),source_v9_id=m.get('source_v9_id'),source_ids=m.get('source_ids'),v=v.round(5).tolist());rows.append(row)
(D/'region_inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf8')
for r in rows:print(r['id'],r['category'],r['lo'],r['hi'],r['label'])
