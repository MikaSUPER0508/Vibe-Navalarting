from pathlib import Path
import numpy as np,json
g={};exec(Path('work/v23/build.py').read_text().split("base=Path(")[0],g)
groups={};done=set();nid=10000
for i in g['faces']:
 if i in done:continue
 if i in g['pairs']:done.add(g['pairs'][i][0])
 groups.setdefault(g['component'][i],[]).append(nid);nid+=1
info=[]
for key,ids in groups.items():
 faces=next(ix for ix in g['components'].values() if ix[0]==key);w=g['tr'][faces].reshape(-1,3)
 info.append((ids,np.ptp(w,axis=0).tolist(),float(g['area'][faces].sum()/2),np.mean(w,axis=0).tolist(),key))
Path('work/v24/components.json').write_text(json.dumps(info))
for h in [.25,.35,.5,.7,1,1.5,2]:
 print(h,sum(len(ids) for ids,dim,area,c,k in info if max(dim)<h),sum(len(ids) for ids,dim,area,c,k in info if max(dim)<h and area<.5))
