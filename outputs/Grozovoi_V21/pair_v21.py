
from survey_v21 import *
from collections import defaultdict
from validate_v8 import exterior
M=np.array([-1.,1.,1.])
TOL=.001
def shell_faces(i):
 v,f=mesh[i]
 if len(v)!=8 or Q.wide(v):return None
 sign=np.sign(v[:,0].mean())
 th,bit,a,b=R.thickness_axis(v)
 if not sign or (v[:,0]*sign).min()<.002 or th>.15:return None
 pair=R.outer_pair(v,f,bit,sign)
 if not pair:return None
 p,t=pair
 area=sum(R.area(q[:,1:]) for q in t)
 if area<.000025:return None
 return p,t,area,th,sign
def nearby(a,b):
 return np.linalg.norm(a[:,None]-b[None]*M,axis=2)
def pair_candidates(g):
 r={s:[] for s in (-1,1)}
 for i in gs[g]:
  p=shell_faces(i)
  if p:r[p[-1]].append((i,*p[:-1]))
 used=set()
 for i,p,t,area,th in r[1]:
  for j,q,u,a,dh in r[-1]:
   if j in used or colors[i]!=colors[j]:continue
   if not np.allclose(p.mean(0),q.mean(0)*M,atol=.001,rtol=0):continue
   e=nearby(p,q);ind=e.argmin(1)
   if len(set(ind))==4 and e.min(0).max()<TOL and e.min(1).max()<TOL:
    yield i,j,p,q[ind],t,u,area
    used.add(j)
    break
if __name__=='__main__':
 for g in ('Bow Hull','Stern Hull'):
  pair=list(pair_candidates(g))
  print(g,'pairs',len(pair), 'sum area',sum(x[-1] for x in pair),Counter(colors[i] for i,*k in pair))
  for i,j,p,q,t,u,a in pair:
   print(i,j,colors[i],p[:,1:].min(0).round(3),p[:,1:].max(0).round(3),round(a,4))

