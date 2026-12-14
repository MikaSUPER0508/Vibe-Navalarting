from probe import *
from pathlib import Path
from collections import Counter
v22=parts(tree(pathlib.Path.home()/'Downloads/Schlieffen-V22.na')); v21=parts(tree()); changed=json.loads((D.parent/'V21_V22_diff.json').read_bytes());ids=changed['added_ids'] if 'added_ids' in changed else []
# use shared actual spatial task selection
from select import region,bounds
sel=[(i,p) for i,p in v22.items() if i not in v21 and region(p,bounds(p)) and p.get('id') in ('701','0')]
for i,p in sel:
 m=v(p);lo,hi=m.min(0),m.max(0)
 if lo[1]>21 and hi[1]<27 and lo[2]>20 and lo[2]<34:
  tri=m[ng.F]; n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]);n/=np.maximum(1.e-9,np.linalg.norm(n,axis=1))[:,None]; c=tri.mean(1)
  front=(n[:,2]>.97)&(c[:,1]>21)&(c[:,1]<27)&(c[:,2]>20)
  side=(abs(n[:,0])>.97)&(c[:,1]>21)&(c[:,1]<27)
  if front.any() or side.any():print(i,p.get('id'),np.round([*lo,*hi],2).tolist(),'front',[(np.round(q,2).tolist()) for q in c[front][:3]],'side',[(np.round(q,2).tolist()) for q in c[side][:2]])

