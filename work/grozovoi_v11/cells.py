from pathlib import Path
import sys,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'grozovoi_v10'))
from build_v10 import *
s,a,g=read(MODEL)
for group in ('Hull Midbody','Bow Hull'):
 for i in g[group]:
  v,f=R.actual(a[i]); lo,hi=v.min(0),v.max(0)
  if hi[2]>43.001 and hi[2]<55.48:
   print(group,i,np.round(lo,4),np.round(hi,4), np.round(np.unique(v[:,2]),6), np.round(np.unique(v[:,1]),5))
print('join source',rows_at(55.47,1)[0])
