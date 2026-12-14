from hull_study import *
from collections import defaultdict
for z in [78,80,85,90,95,100,105,110,112,114,116,118,119]:
 b,t,w,s=section(z);h=defaultdict(float)
 for a,c in s:
  if abs(a[1]-c[1])<.0008:h[round(float((a[1]+c[1])/2),3)]+=abs(float(c[0]-a[0]))
 print(z,'top',t,'horizontal',sorted(h.items(),key=lambda p:-p[1])[:6])
T=V[F[next(r for r in C if r['id']==24235)['ix']]];v=np.unique(T.reshape(-1,3).round(4),axis=0);q=v[(v[:,1]>19)&(abs(v[:,2])<4)&(abs(v[:,0])<1.9)]
print('rimtop',q[np.argsort(q[:,1])[-60:]].tolist())
for r in C:
 s=np.array(r['size'])
 if r['hi'][1]>30 and r['area']>.15: print('high',r['id'],round(r['area'],2),r['lo'],r['hi'])
