from common39 import *
r=Revision(green);p=r.parts
pairs=[]
def prism(points,lo,hi):
 a=Polygon(points)
 assert a.is_valid and a.area>1.e-6,points
 v=np.array([[x,y,z] for x,z in points for y in (lo,hi)])
 for j in range(4):
  a,b,c,d=np.roll(np.arange(4),j)
  for l,h in [(0,1),(1,0)]:
   g=v[[2*a+l,2*b+l,2*a+h,2*b+h,2*d+l,2*c+l,2*d+h,2*c+h]]
   if g[:4,2].mean()<=g[4:,2].mean():continue
   try:base.check_forward(0,*ng.mesh(ng.make_vertex_hull(0,g,decimals=8)))
   except (AssertionError,ValueError):continue
   return g
 raise ValueError(points)
def new(i,g,paint,ref):
 u=ng.make_vertex_hull(i,g,color=paint,armor=5,decimals=8)
 if i in p:r.edits[i]=u
 else:r.add(u,memberships(r,ref))
 return i
# Offset the exact wall by 0.15m normal to each flat, mitered at each station.
rings=[]
for level,index,first,complete in [(24.609,240011,12236,False),(26.209,240014,12250,True)]:
 half=[]
 for i in range(first,first+8):
  v=verts(p[i])
  if not half:half.append(v[4:][np.argmax(v[4:,0])][[0,2]])
  half.append(v[:4][np.argmax(v[:4,0])][[0,2]])
 if not complete:half[-1]=np.array([2.49843,28.6785])
 path=np.array([[-x,z] for x,z in half[::-1]]+half)
 normals=[]
 for a,b in zip(path,np.roll(path,-1,axis=0)):
  dx,dz=b-a
  normals.append(np.array([dz,-dx])/np.hypot(dx,dz))
 outer=[]
 for j,a in enumerate(path):
  n,m=normals[j-1],normals[j]
  if not complete and j in (0,len(path)-1):
   offset=np.array([.15/((m if j==0 else n)[0]),0])
  else:offset=(n+m)*.15/(1+n@m)
  outer.append(a+offset)
 ids=[]
 for j in range(len(path)-int(not complete)):
  k=(j+1)%len(path)
  g=prism([path[j],path[k],outer[k],outer[j]],level-.015,level+.015)
  ids.append(new(index+j if j<3 else r.next_id,g,'647075',index))
 pairs.extend((a,b,4) for a,b in zip(ids,ids[1:]))
 if complete:pairs.append((ids[-1],ids[0],4))
 rings.append((level,ids,first))
# Preserve arch ends and bring the inner wall returns back to the curved body.
arch=[]
for start,wall,other,top,s,side,end,cz in [
 (43012,43161,43159,43158,-1,1,.34914,17.928),(43012,43170,43168,43167,1,1,.34914,17.928),
 (43172,43323,43325,43322,-1,-1,.53029,-15.0525),(43172,43332,43334,43331,1,-1,.53029,-15.0525)]:
 v=verts(p[wall])
 u=clone(p[top]);length=abs(xyz(u)[0])-end
 u.find('scale').set('y',str(round(length,7)));r.edits[top]=u
 # Place a transverse return from the free edge to the actual funnel skin.
 back=verts(p[start]);cross=back[back[:,0]>0];cross=cross[cross[:,1]<11]
 slope=np.diff(cross[:,2])[0]/np.diff(cross[:,0])[0]
 def z(x):return cross[0,2]+slope*(x-cross[0,0])
 z0=v[:,2].min() if side>0 else v[:,2].max()
 x1=end+.029667
 g=prism([(s*end,z0),(s*x1,z0),(s*x1,z(x1)),(s*end,z(end))],18.334,19.984)
 i=new(r.next_id,g,'6B777B',wall)
 pairs.append((wall,i,2))
 a=verts(p[other]);a[np.abs(a[:,0])<3.1,0]=3*s;r.mesh(other,a)
 arch.append((wall,top,i,start))
restore(r,'FF0000')
c=r.commit(red)
gaps(c,pairs,'red_seams')
m=survey_mesh(c)
from shapely import Point
errors=[]
for y,ids,first in rings:
 body=section(m,list(range(first,first+8+int(first==12236))),y)
 for i in ids:
  poly=cut(m[i][0],y)
  assert poly.distance(body)<.001
  for x,_,z in verts(c[i]):
   if Point(x,z).distance(body)<.01:errors.append(Point(x,z).distance(body.boundary))
assert len(errors)>=4*sum(len(a) for _,a,_ in rings) and max(errors)<.001
db=np.load(W.parent/'schlieffen_v36/upper_stock.npz')
for wall,top,i,start in arch:
 assert cut(m[i][0],19.1).distance(cut(m[start][0],19.1))<.001
 a=stock(c[top],db['1557']).reshape(-1,3)
 v=verts(c[wall]);d=np.linalg.norm(v[v[:,1]>19.9,None,:]-a[None,:,:],axis=2).min(1)
 assert max(d)<.001,d
print('ring body',len(errors),max(errors))
report('red_fit',dict(rings=rings,returns=arch,max_error=max(errors)))
