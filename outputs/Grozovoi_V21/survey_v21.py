
from pathlib import Path
import sys,shutil,hashlib
from collections import Counter
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'Grozovoi_V20'))
import refit_v20 as Q
R,A=Q.R,Q.A
LIVE=Q.LIVE.with_name('Grozovoi_V20.na')
BASE=D/'input_marked_V20.na'
if not BASE.exists(): shutil.copyfile(LIVE,BASE)
ship,ps,gs=R.read(BASE)
_,prior,pg=R.read(Q.MODEL)
mesh={i:R.geom(p) for i,p in ps.items()}
group={i:k for k,ids in gs.items() for i in ids}
colors={i:p.find('color').get('hex').upper() for i,p in ps.items()}
red=[i for i,c in colors.items() if c=='FF0000']
blue=[i for i,c in colors.items() if c=='0000FF']
yellow=[i for i,c in colors.items() if c=='FFFF00']
def count():
 print('source',A.digest(BASE),len(ps),Counter(colors.values()),Counter(p.get('id') for p in ps.values()), {g:len(v) for g,v in gs.items()})
 print('prior',len(prior),'same ids',len(set(ps)&set(prior)),'exact',sum(i in prior and A.canonical(p)==A.canonical(prior[i]) for i,p in ps.items()))
 for c in ('0000FF','FFFF00','FF0000'):
  print(c)
  for i in [i for i in colors if colors[i]==c]:
   v,f=mesh[i]
   print(i,group.get(i),ps[i].get('id'),v.min(0).round(4),v.max(0).round(4), 'th',round(R.thickness_axis(v)[0],4) if len(v)==8 else '', 'prior',prior.get(i) is not None)
 for g in Q.HULLS:
  print(g,'cross / paint',Counter((Q.wide(mesh[i][0]),colors[i]) for i in gs[g]))
if __name__=='__main__':count()

