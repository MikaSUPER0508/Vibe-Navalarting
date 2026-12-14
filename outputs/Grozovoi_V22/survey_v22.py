
from pathlib import Path
import sys,shutil
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V21'))
import refit_v21 as L
R,A,B,N,S,Q=L.R,L.A,L.B,L.N,L.S,L.Q
LIVE=L.LIVE.with_name('Grozovoi_V21.na')
BASE=D/'input_marked_V21.na'
OUT=D/'Grozovoi_V22.na'
if not BASE.exists():shutil.copyfile(LIVE,BASE)
ship,ps,gs=R.read(BASE)
_,prior,pg=R.read(L.OUT)
gmem={i:g for g,ids in gs.items() for i in ids}
mesh={i:R.geom(p) for i,p in ps.items()}
colors={i:p.find('color').get('hex').upper() for i,p in ps.items()}
marks={c:[i for i,k in colors.items() if k==c] for c in R.MARK}
if __name__=='__main__':
 print('input',A.digest(BASE),len(ps),Counter(colors.values()),{k:len(v) for k,v in gs.items()})
 for c,ids in sorted(marks.items()):
  print(c,len(ids))
  for i in ids:
   v,f=mesh[i];p=ps[i]
   print(i,gmem.get(i),p.get('id'),v.min(0).round(4),v.max(0).round(4),round(N.volume(v,f),5),i in prior)
 for name in ['Deck','Deck Edges','Stern Hull','Bow Hull']:
  print(name,'low',sum(mesh[i][0][:,2].max()<-52 for i in gs[name]),'fore',sum(mesh[i][0][:,2].min()>=52.999 for i in gs[name]))

