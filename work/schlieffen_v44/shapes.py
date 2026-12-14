from info import *
from collections import defaultdict
def components(t):
 d=defaultdict(list)
 for i,tri in enumerate(t):
  for v in tri:d[tuple(v.round(5))].append(i)
 seen=set()
 for i in range(len(t)):
  if i in seen:continue
  todo=[i];ids=[]
  while todo:
   j=todo.pop()
   if j in seen:continue
   seen.add(j);ids.append(j)
   for v in t[j]:todo.extend(d.pop(tuple(v.round(5)),[]))
  yield t[ids]
cs=[]
for n,t in enumerate(src):
 v=t.mean(1)
 a=t[(abs(v[:,0])<8)&(v[:,1]>5.3)&(v[:,2]>-76)&(v[:,2]<-55)]
 if len(a):
  for u in sorted(components(a),key=len,reverse=True):
   l,h=u.min((0,1)),u.max((0,1))
   if __name__=='__main__' and h[1]>5.6 and h[0]>0 and (len(u)>6 or max(h-l)>1): print(len(cs),n,len(u),l.round(4),h.round(4))
   cs.append(u)
