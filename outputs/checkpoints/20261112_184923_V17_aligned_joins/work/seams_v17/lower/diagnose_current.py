from pathlib import Path
import sys,json,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F
tree=E.parse(R/'work/seams_v17/input.na');meta={p['instanceId']:p for p in json.loads((R/'work/seams_v17/input_parts.json').read_text('utf-8'))};rows=[]
for e in tree.findall('./ship/part'):
 i=int(e.get('instanceId'))
 if e.get('id')!='701':continue
 v=read701(e);lo,hi=v.min(0),v.max(0);p=meta.get(i,{})
 if 521<=i<=549 or i==517 or (lo[1]<10.5 and hi[1]>0 and -8<lo[0]<8):
  row=dict(id=i,category=p.get('category'),label=p.get('label'),lo=lo.tolist(),hi=hi.tolist(),v=v.tolist());rows.append(row)
  print(i,p.get('category'),np.round(lo,4),np.round(hi,4),p.get('label'))
(D/'inventory.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
