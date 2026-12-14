from pathlib import Path
import sys,json,pickle,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;W=Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work')
sys.path.insert(0,str(D.parent));from native_geometry import mesh
src=pickle.loads((W/'parsed.pkl').read_bytes());v=src['v']*15
components={g['group']:g['components'] for g in json.loads((D.parent/'reference/components.json').read_text('utf-8'))}
source=[]
for index in [8,32]:
 c=components[63][index];f=src['groups'][63]['faces'][c['indices']];used=np.unique(f);remap={int(k):j for j,k in enumerate(used)};vv=v[used];ff=np.vectorize(remap.get)(f)
 source.append(dict(name=f'source_{index}',v=vv.tolist(),f=ff.tolist()))
 print('SOURCE',index,'verts',len(vv),'bound',vv.min(0),vv.max(0));print('yzunique',np.unique(np.round(vv[:,[1,2]],4),axis=0).tolist())
rows=[];current=[]
for e in E.parse(D.parent/'input.na').findall('./ship/part'):
 m=mesh(e)
 if m is None:continue
 vv,ff=m;lo,hi=vv.min(0),vv.max(0)
 if lo[2]<-125 and hi[2]>-138 and lo[1]<-3 and lo[0]>-.7 and hi[0]<.7:
  i=int(e.get('instanceId'));rows.append(dict(i=i,id=e.get('id'),lo=lo.tolist(),hi=hi.tolist(),color=e.find('color').attrib))
  current.append(dict(name=f'current_{i}',v=vv.tolist(),f=ff.tolist()))
print('CURRENT',json.dumps(rows,indent=2))
(D/'inspection.json').write_text(json.dumps(dict(source=source,current=current,rows=rows),indent=2),'utf-8')
