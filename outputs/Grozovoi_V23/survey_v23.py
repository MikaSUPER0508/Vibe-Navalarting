
from pathlib import Path
import sys,shutil,json
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V22'))
import survey_v22 as V
R,A,Q,S,B,N=V.R,V.A,V.Q,V.S,V.B,V.N
LIVE=V.LIVE.with_name('Grozovoi_V22.na')
BASE=D/'input_marked_V22.na'
OUT=D/'Grozovoi_V23.na'
if not BASE.exists():shutil.copyfile(LIVE,BASE)
ship,ps,gs=R.read(BASE)
_,prior,pg=R.read(V.OUT)
mesh={i:R.geom(p) for i,p in ps.items()}
members={i:k for k,ids in gs.items() for i in ids}
marks={i:p.find('color').get('hex') for i,p in ps.items() if p.find('color').get('hex').upper() in R.MARK}
if __name__=='__main__':
 print(A.digest(BASE),len(ps), {g:len(v) for g,v in gs.items()},Counter(marks.values()))
 for i,c in marks.items():
  v,f=mesh[i];print(i,c,members.get(i),v.min(0).round(5),v.max(0).round(5))
 print('changed geometry',[(i,members.get(i)) for i in ps if i in prior and len(mesh[i][0])==8 and np.linalg.norm(mesh[i][0]-R.geom(prior[i])[0],axis=1).max()>.001])
 print('removed',set(prior)-set(ps),'added',set(ps)-set(prior))
 for g in ('Upper Screens','Deck Edges'):
  v=np.concatenate([mesh[i][0] for i in gs[g]])
  print(g,v.min(0),v.max(0))

