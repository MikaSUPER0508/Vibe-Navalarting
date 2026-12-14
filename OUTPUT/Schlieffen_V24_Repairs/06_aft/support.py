from aft_survey import *
for k,t in SRC.items():
 if k[0] not in (STERN,MID):continue
 for i,q in enumerate(components(t)):
  a,b=q.min((0,1)),q.max((0,1)); x,y,z=(a+b)*.5
  if (abs(x)<6.85 and 5.48<y<10 and -75.1<z<-59):
   if a[2]>-76 and b[2]<-58.9 and a[1]>5.30 and b[1]<10 and np.ptp(q.reshape(-1,3),axis=0).max()>.075:
    print(k[0].split('_')[-2],k[1][:8],i,len(q),bounds(q))
for p in M.parts.values():
 q=mesh(p)
 if q is None: continue
 v,_=q; a,b=v.min(0),v.max(0); x,y,z=(a+b)*.5
 if abs(x)<.2 and b[1]>5 and -78<z<-58:
  print('support',p.get('instanceId'),p.get('ignorePhysics'),f(a),f(b))

