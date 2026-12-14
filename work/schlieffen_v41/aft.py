from job import *
from contact import touch
r=Revision(second);p=r.parts
v=verts(p[1393])[[1,3,5,7]]
plane=np.linalg.lstsq(np.c_[v[:,[0,2]],np.ones(4)],v[:,1],rcond=None)[0]
u=verts(p[9823]);u[::2,1]=np.c_[u[::2][:,[0,2]],np.ones(4)]@plane-.00025
r.mesh(9823,u)
t=list(source_hull().values())[7]
a=t[(abs(t[:,:,1]-18.3345).max(1)<.00001)&(t[:,:,2].mean(1)<-2)]
src=max(polygon_parts(unary_union([Polygon(q[:,[0,2]]).buffer(0) for q in a])),key=lambda q:q.area)
plan=src.union(box(-2.9,-7.3,2.9,-6.8)).simplify(.00005)
plates=lay(r,plan,18.149,18.334,270109,[270109,270110,270111,270112])
r.removed.update([64041,64042,9997,9998,9999,10000,10001,10002,10003,10004,274451,274452])
new=[];curves=[]
def add(a,b,h=.87,tilt=0):
 i=rail(r,a,b,18.334,h)
 if tilt:
  u=r.additions[i];ang=xyz(u,'rotation')[1];mid=(np.array(a)+b)*.5
  outward=np.dot(mid-center,[np.sin(np.radians(ang)),np.cos(np.radians(ang))])
  u.find('rotation').set('z',str(-tilt if outward>0 else tilt))
  curves.append(i)
 new.append(i)
for s in (-1,1):
 for path in [[(0,-3.487),(.64,-3.555),(1.214,-3.69),(1.76,-3.905),(2.316,-4.217),(2.59,-4.26),(3.47,-3.984),(4.16,-3.75),(4.866,-3.6615)],[(4.866,-8.151),(4.36,-8.153),(4.06,-8.26),(3.944,-8.55),(3.944,-10.32),(3.944,-11.235)]]:
  for (x,z),(X,Z) in zip(path,path[1:]):add((x*s,z),(s*X,Z))
 for x,z,angles in [(4.866,-5.901,np.arange(-90,91,18)),(4.434,6.6795,np.arange(-135,91,15))]:
  center=np.array([s*x,z]);points=[center+2.24*np.array([s*np.cos(q),np.sin(q)]) for q in np.radians(angles)]
  for a,b in zip(points,points[1:]):add(a,b,.738,11)
 # Return at the two stock fore round ends
 add(points[0],(2.01*s,6.14),.77)
 add(points[-1],(3.95*s,9.23),.77)
c=r.commit(target);m=survey_mesh(c)
actual=section(m,plates,18.23)
print('plates',len(plates),'delta',plan.difference(actual.buffer(.001)).area,actual.difference(plan.buffer(.001)).area)
assert plan.difference(actual.buffer(.001)).area<.00001 and actual.difference(plan.buffer(.001)).area<.00001
n,bad=supports(c)
print('stairs',staircheck(c))
assert not bad and not staircheck(c)
assert touch(m[9823][0],m[1393][0]) and not touch(m[9823][0],m[1393][0],.00001)
save('aft',dict(plates=plates,rails=new,curves=curves,posts=n,source_area=src.area,outline_area=plan.area))
