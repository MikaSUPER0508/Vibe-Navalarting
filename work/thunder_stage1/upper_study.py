from collections import defaultdict
from pathlib import Path
import numpy as np
from build import C,V
from upper import horizontal_section,ring
from meshops import unit,normal
for k in ['midfront0','midfront1','midfront2','midback1','midback2']:
    t=V[C[k]]
    print(k)
    for y in ([5.95,5.999,7.67,7.85,7.905,8.31,8.36,8.41,8.88,10.37,10.416,11.962] if k=='midfront0' else [3.65,4.,4.5,5.,5.92,6.12,6.4,6.6,6.99]):
        sec=horizontal_section(t,y)
        if len(sec):
            print(y,sec.min(0).round(2),sec.max(0).round(2))
print('mast source')
for key in C.files:
    if not key.startswith('midback'): continue
    pp=V[C[key]]
    lo,hi=pp.min((0,1)),pp.max((0,1))
    if hi[1]>8.4 and lo[1]<13.1 and hi[1]-lo[1]>.8 and lo[2]>-22.9 and hi[2]<-18.0 and hi[0]-lo[0]<1.3:
        print(key,len(pp),lo.round(2),hi.round(2))

