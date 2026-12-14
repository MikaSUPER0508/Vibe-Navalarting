from plan import *
import json
low=[i for i in low if V[i][:,2].max()<=90.131]
upper=[i for i in upper if i not in range(270317,270461)]
pairs={}
for i in low+upper:
 v=V[i]
 assert v[:,2].min()>=-93.611 and v[:,2].max()<=90.131
 assert np.allclose(v[::2,1:],v[1::2,1:],atol=.00001)
 a,b=v.copy(),v.copy()
 a[1::2,0]=a[::2,0]+np.sign(a[1::2,0])*.12 if i in low else np.sign(a[::2,0])*6.75
 b[::2,0]=b[1::2,0]+np.sign(b[::2,0])*.12 if i in low else np.sign(b[1::2,0])*6.75
 r.mesh(i,a)
 pairs[i]=part(r,b,i)
for first in rings:
 for i in range(first,first+36):
  v=V[i].copy();v[v[:,1]<v[:,1].mean(),1]=2.7
  r.mesh(i,v)
# independent rings of cross sections
Z=np.array([-93.52,-80,-73.94,-62,-55.54,-49,-46.34,-37,-27.9,-9.4,14,27.2,43,52.2,63.35,84.94])
B=np.array([2.55,4.6,5.7,8.2,9.7,11,11.5,12.4,13.2,13.6,13.2,12.4,10.9,9.8,8.45,5.1])
T=np.array([7.1,8.4,9.4,10.7,11.4,12.1,12.45,12.8,13.2,13.6,13.2,12.4,11,10.5,9.35,7.1])
Y=[-7.4,-7.28,-2.5,-1.48,-.25,2.58,2.7]
def node(j,k):
 y=Y[k];w=B[j]+(T[j]-B[j])*min(1,(y+7.4)/5.92)
 z=Z[j]+(np.clip((y+1.48)/1.23,0,1)*2.12 if j==len(Z)-1 else 0)
 return w,y,z
pieces={}
def add(v,mm,kind):
 u=make_child(p[407],r.next_id,np.array(v),'626D70')
 u.find('armor').set('value',str(mm))
 n=r.add(u,('1',));pieces[n]=(kind,mm)
def face(j,k,mode,off=0):
 q=[]
 for h in [k,k+1]:
  w,y,z=node(j,h)
  x1,x2={'full':(-w,w),'left':(-w,-w+.12),'right':(w-.12,w),'cap':(-w+.12,w-.12)}[mode]
  q.extend([[x1,y,z+off],[x2,y,z+off]])
 return q

for j in range(len(Z)-1):
 mid=(Z[j]+Z[j+1])/2
 thick=80 if mid<-62 or -49<mid<-37 or mid>43 else 50
 for k in range(6):
  def at(t,mode):
   return np.array(face(j,k,mode))*(1-t)+np.array(face(j+1,k,mode))*t
  cut=.12/(Z[j+1]-Z[j])
  start=cut if j==0 else 0
  end=1-cut if j==len(Z)-2 else 1
  if start or end<1:
   a,b=(0,start) if start else (end,1)
   mm=([50,75,150,220,300,80] if start else [50,75,75,260,300,80])[k]
   add(np.vstack([at(b,'full'),at(a,'full')]),mm,'end')
  for mode in (['full'] if k in (0,5) else ['left','right']):
   add(np.vstack([at(end,mode),at(start,mode)]),thick if k==5 else 50 if k==0 else (60 if thick==80 else 50),['floor','side','side','side','side','roof'][k])
out=K/'Schlieffen_V49.na'
r.details.update(pairs=pairs,box=pieces)
f=r.commit(out)
print(len(f),len(pairs),len(pieces))
