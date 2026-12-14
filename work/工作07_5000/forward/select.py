from probe import *
from collections import Counter
from pathlib import Path
v22=Path.home()/'Downloads/Schlieffen-V22.na';a,b=parts(tree()),parts(tree(v22))
def bounds(p):
 if p.get('id') in ('0','701'):
  q=v(p);return np.r_[q.min(0),q.max(0)]
 q=xyz(p,'position');return np.r_[q-1.,q+1.]
def region(p,bb):
 return bb[3]>=-9 and bb[0]<=9 and bb[4]>=10.20 and bb[1]<=54 and bb[5]>=18 and bb[2]<=57
sel=[p for i,p in b.items() if i not in a and region(p,bounds(p))]
print('selected',len(sel),Counter((p.get('id'),p.find('color').get('hex')) for p in sel))
rids=[i for i,p in a.items() if i not in b and region(p,bounds(p))]
print('removed',len(rids),[(i,a[i].get('id'),a[i].find('color').get('hex'),np.round(bounds(a[i]),2).tolist()) for i in rids])
changed=[]
for i in set(a)&set(b):
 if ET.tostring(a[i])!=ET.tostring(b[i]) and region(b[i],bounds(b[i])): changed.append(i)
print('changed',len(changed),changed)

