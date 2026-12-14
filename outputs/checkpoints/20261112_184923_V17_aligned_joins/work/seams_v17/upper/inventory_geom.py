from pathlib import Path
import sys,json,collections,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F,volume
m={p['instanceId']:p for p in json.loads((D.parent/'input_parts.json').read_text('utf8'))};nodes={int(e.get('instanceId')):e for e in E.parse(D.parent/'input.na').findall('./ship/part')}
rows=[]
for i,e in nodes.items():
 if e.get('id')!='701':continue
 v=read701(e);lo,hi=v.min(0),v.max(0)
 if lo[1]<14.95 or hi[1]>24 or lo[0]>10 or hi[0]<-10:continue
 err=0
 for t in v[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);a=np.linalg.norm(n)
  if a>1e-9:err=max(err,float(((v-t[0])@(n/a)).max()))
 p=m[i];r=dict(id=i,cat=p.get('category'),label=p.get('label'),lo=lo.tolist(),hi=hi.tolist(),error=err,v=v.tolist(),source_ids=p.get('source_ids'),source_v9_id=p.get('source_v9_id'))
 rows.append(r)
(D/'inventory.json').write_text(json.dumps(rows,indent=2),'utf8')
for r in rows:
 print(r['id'],r['cat'],np.round(r['lo'],3).tolist(),np.round(r['hi'],3).tolist(),'err',round(r['error'],4),r['label'])
