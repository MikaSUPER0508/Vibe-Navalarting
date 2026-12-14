from common39 import *
from shapely import Point
r=Revision(W/'05_original.na');p=r.parts
for i in (30054,30055):
 u=clone(p[i]);u.find('position').set('z','30.6615');u.find('scale').set('z','0.7893')
 r.edits[i]=u
# Place the landing post on the exposed floor, beyond the rising wall.
for i in (68009,68019):
 u=clone(p[i]);u.find('position').set('x',str(np.sign(xyz(u)[0])*3.922))
 u.find('scale').set('z','.134');r.edits[i]=u
# Close each steel insert to its neighbouring sides and move the finish joints with it.
adjust={29.8006:29.7985,30.5564:30.5585,27.4431:27.441,28.6764:28.6785,28.68:28.6785}
for i in [130003,130004,130005,130006,62136,62138,62139,62141,62146,62148,270471,270472,*range(270203,270211),62265,62287]:
 v=verts(p[i])
 for q in v:
  for a,b in adjust.items():
   if abs(q[2]-a)<.00005:q[2]=b
  for a,b in [(4.94035,4.93825),(5.57615,5.57825),(5.3379,5.34)]:
   if abs(abs(q[0])-a)<.00005:q[0]=np.sign(q[0])*b
 r.mesh(i,v)
for i in [62255,62278]:
 v=verts(p[i]);v[v[:,2]<32,2]=31.6785;r.mesh(i,v)
# Overlaid 3 mm filler strips on the aft stair landings are already covered.
r.removed.update([270253,270254,270257,270258])
# Mate the two cheek pieces to the actual narrow funnel facets.
for i in [9820,9823]:
 q=verts(p[i])
 for pt in q:
  if abs(pt[0])>3:continue
  z=pt[2]
  x=2.121+(-5.3205-z)*.477/.621 if z>-5.94 else 2.598+(-5.9415-z)*.3/.7245
  pt[0]=np.sign(pt[0])*x
 r.mesh(i,q)
c=r.commit(out)
pairs=[(130003,12529,4),(130003,12530,4),(130005,12538,4),(130005,12539,4),(130003,130004,4),(130005,130006,4),(130004,62146,4),(130006,62148,4),(130004,270207,4),(130006,270208,4),(12536,62287,2),(12527,62265,2),(9743,62278,2),(9735,62255,2),(62139,270205,2),(62141,270206,2)]
gaps(c,pairs,'deck_seams')
m=survey_mesh(c)
d=np.load(W/'open_stock.npz')
cache={}
feet=[]
for i,x in c.items():
 if x.get('id') not in d:continue
 y=xyz(x)[1];v=d[x.get('id')].reshape(-1,3);zs=np.unique(np.rint(v[v[:,1]<.0001,2]))
 points=stock(x,np.array([[0.,0.,z] for z in zs]))
 if y not in cache:cache[y]=section(m,[j for j,(t,l,h) in m.items() if l[1]<y-.0003<h[1]],y-.0003)
 for X,_,Z in points:feet.append([i,X,Z,Point(X,Z).distance(cache[y])])
print('posts',len(feet),max(q[3] for q in feet))
assert max(q[3] for q in feet)<.001
report('post_support',feet)
for i,j in [(270253,270261),(270254,270262),(270257,270263),(270258,270264)]:
 t,l,h=survey_mesh({i:p[i]})[i]
 q=cut(t,(l[1]+h[1])/2)
 rem=q.difference(cut(m[j][0],(l[1]+h[1])/2).buffer(.0003))
 assert rem.area<.000045,rem.area
print('total',len(c),'701',sum(x.get('id')=='701' for x in c.values()))
