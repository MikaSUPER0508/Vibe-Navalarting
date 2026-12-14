from probe import *
g=np.load('bounds.npz')
for i,u in p.items():
 k=u.get('id')
 if k in db and i not in m:
  t=stock(u,db[k]);m[i]=t,t.min((0,1)),t.max((0,1))
def surfaces():
 a=[];ids=[]
 for i,(t,l,h) in m.items():
  if p[i].get('id') not in ('701','0','789') or h[1]<5:continue
  u=t[:,1]-t[:,0];v=t[:,2]-t[:,0];n=np.cross(u,v)
  sel=n[:,1]>1e-7
  a.extend(t[sel]);ids.extend([i]*sum(sel))
 t=np.array(a);o=t[:,0];a=t[:,1]-o;b=t[:,2]-o;det=a[:,0]*b[:,2]-a[:,2]*b[:,0]
 return np.array(ids),t,t.min(1),t.max(1),o,a,b,det
ids,T,L,H,O,A,B,D=surfaces()
def cast(x,z,y=50,lo=4.9):
 k=np.where((L[:,0]<=x+1e-7)&(H[:,0]>=x-1e-7)&(L[:,2]<=z+1e-7)&(H[:,2]>=z-1e-7)&(L[:,1]<=y)&(H[:,1]>=lo))[0]
 a=A[k];b=B[k];X=x-O[k,0];Z=z-O[k,2]
 u=(X*b[:,2]-Z*b[:,0])/D[k];v=(Z*a[:,0]-X*a[:,2])/D[k]
 h=O[k,1]+a[:,1]*u+b[:,1]*v
 return sorted([(float(Y),int(ids[i])) for i,Y in zip(k[(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)],h[(u>=-1e-6)&(v>=-1e-6)&(u+v<=1.000001)]) if lo<=Y<=y],reverse=True)
if __name__=='__main__':
 for k in ['gm065','gm952','gm012','gm003','gm016','gm700','gm001','gm002','gm400','gm518']:
  print(k)
  for a in g[k]:
   x,y,z=(a[:3]+a[3:])/2
   if x>=-.1:print(round(float(x),2),round(float(z),2),round(float(a[1]),2),cast(x,z,a[1]+.5)[:1])
 for z in [43.4,43.66,44,44.45,-37.8,-37.4,-37,-36.6]:
  print(z,[cast(x,z,8.1)[:1] for x in ([8.95,9.2,9.6,10] if z>0 else [5.9,6.3,6.65,7.05])])
