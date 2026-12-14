from model import *
from contact import touch
from collections import defaultdict
db.update(dict(np.load('extra.npz')))
data=json.load(open('record.json'))
tags=data['tags'];category={i:k for k,v in tags.items() for i in v}
out=K/'Schlieffen_V47.na'
c=Revision(out).parts
added=set(c)-set(p)
def meshof(u):
 k=u.get('id')
 if k=='701' or k=='0':
  v,f=ng.mesh(u);a=v[f]
 else:a=stock(u,db[k])
 return a,a.min((0,1)),a.max((0,1))
M={i:(meshof(c[i]) if i in added or c[i].get('id')=='318' else m[i]) for i in c if i in m or i in added}
keys=np.array(list(M));lo=np.array([q[1] for q in M.values()]);hi=np.array([q[2] for q in M.values()])
def contacts():
 adj=defaultdict(list);delta=.00099
 for i in sorted(added):
  t,l,h=M[i]
  for j in keys[((lo<h+delta)&(hi>l-delta)).all(1)]:
   if i==j or j in added and i>j:continue
   if touch(t,M[j][0],delta):
    adj[i].append(int(j))
    if j in added:adj[int(j)].append(i)
 (K/'contacts.json').write_text(json.dumps(adj))
 print('loose',[(i,category[i]) for i in sorted(added) if not adj[i]])
 known=set(p)
 while True:
  old=len(known);known.update(i for i in added if any(j in known for j in adj[i]))
  if old==len(known):break
 print('disconnected',sorted(added-known))
 for tag in ['stairs','ladders','fixed_ladders','cross_ladders','guards','boats','vents','pillars','fairleads','bollards','hatches','rafts','ports','lifebuoys','crossing','chocks']:
  print(tag,Counter(category.get(j,'old') for i in tags[tag] for j in adj[i]))
 print('stairs',staircheck(c))
 for i,j in staircheck(c):print(i,j,touch(M[i][0],M[j][0],.05))
 for i in tags['guards']:
  a,b=posts(c[i])[[0,-1]]
  for x,y,z in posts(c[i]):
   support=[j for j in adj[i] if c[j].get('id') in ['701','0'] and MultiPoint(M[j][0].reshape(-1,3)[:,[0,2]]).convex_hull.distance(Point(x,z))<.001 and M[j][2][1]>=y-.001]
   if not support:print('check rail',i,x,y,z,adj[i])
if __name__=='__main__':contacts()
