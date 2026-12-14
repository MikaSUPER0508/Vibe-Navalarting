import sys
sys.path.insert(0,'../schlieffen_v41')
from job import *
K=Path(__file__).resolve().parent
base.HERE=K
r=Revision(K/'input.na');p=r.parts
if __name__=='__main__':
 m=survey_mesh(p)
 for z in [-115,-90,-42,0,47,75,123]:
  print('z',z)
  for i,(t,l,h) in m.items():
   if l[2]<=z<h[2] and h[0]>4 and h[1]>-1 and l[1]<6 and h[1]-l[1]>.08:print(i,color(p[i]),l.round(2),h.round(2))
 print('palette',Counter(color(u) for u in p.values()).most_common(25))
 print(ng.mesh(p[4])[1])
