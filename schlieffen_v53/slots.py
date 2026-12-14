from check import *
from collections import defaultdict
vents=[i for i,u in q.items() if u.get('id')=='1148']
def generate(i):
 v=ng.mesh(q[i])[0]
 # find paired top corners along the inner and outer arcs
 top=np.where((v[:,1]>23.415)|((v[:,1]>23.03825) & (v[:,1]<23.05)))[0]
 outer=sorted([int(j) for j in top if v[j,1]<23.1],key=lambda j:v[j,2])
 inner=sorted([int(j) for j in top if v[j,1]>23.3],key=lambda j:v[j,2])
 assert len(outer)==len(inner)==2
 o0,o1=v[outer][:,[0,2]];i0,i1=v[inner][:,[0,2]]
 A=o1-o0;B=i0-o0;C=i1-i0-A
 holes=[]
 for j in vents:
  u=q[j];pos=xyz(u)
  if (pos[[0,2]]<v[:,[0,2]].min(0)-.34).any() or (pos[[0,2]]>v[:,[0,2]].max(0)+.34).any():continue
  theta=np.arange(96)*2*np.pi/96
  disk=(pos+(.456*np.array([np.cos(theta),theta*0,np.sin(theta)]).T*xyz(u,'scale'))@ng.rotation(u.find('rotation')).T)[:,[0,2]]
  x,y=np.linalg.solve(np.stack([A,B],axis=1),(disk-o0).T)
  for _ in range(6):
   x,y=np.linalg.solve(np.stack([A,B],axis=1),(disk-o0-np.outer(x*y,C)).T)
  if x.min()<1 and x.max()>0 and y.min()<1 and y.max()>0:
   holes.append((max(0.,x.min()),min(1.,x.max()),y.min(),y.max()))
 if not holes:return
 stop=0;gaps=[]
 for x,X,_,_ in sorted(holes):
  if x-stop>.007:gaps.append((stop,x))
  stop=max(stop,X)
 if 1-stop>.007:gaps.append((stop,1))
 return v,outer,inner,gaps,min(h[2] for h in holes),max(h[3] for h in holes)
panels=[i for i in q if i in B and q[i].get('id')=='701' and 23.037<B[i][0,1]<23.039 and 23.415<B[i][1,1]<23.418]
if __name__=='__main__':
 for i in panels:
  t=generate(i)
  if t and i<270000:print(i,t[1],t[2],np.round(t[3],3).tolist(),round(t[4],3),round(t[5],3))

def pieces(i):
 t=generate(i)
 if not t:return []
 v,outer,inner,gaps,mn,mx=t
 assert mn>.112
 def make(x,X,y,Y):
  w=v.copy()
  for k in (0,2):
   a,b=v[np.array(outer)+k];c,d=v[np.array(inner)+k]
   for j,f in [(0,x),(1,X)]:
    lo=a+(b-a)*f;hi=c+(d-c)*f
    w[outer[j]+k]=lo+y*(hi-lo);w[inner[j]+k]=lo+Y*(hi-lo)
  return w
 return [make(0,1,0,.11)]+[make(x,X,.11,1) for x,X in gaps]
