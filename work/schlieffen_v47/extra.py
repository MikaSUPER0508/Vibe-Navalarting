from fittings import *
db.update(dict(np.load('extra.npz')))
def remember(i):
 new[i]=meshof(r.additions[i])
def blocked(a,ignore=(),eps=.008):
 t,l,h=a
 for i in nearby(l-eps,h+eps):
  if i in ignore:continue
  b,L0,H0=M[i]
  if touch(t,b,eps):return i
 for i,(b,L0,H0) in new.items():
  if i not in ignore and np.all(l-eps<=H0) and np.all(h+eps>=L0) and touch(t,b,eps):return i
 return None
def test(k,pos,scale,rot):
 u=clone(p[62084]);u.set('id',str(k));setv(u,'position',pos);setv(u,'scale',scale);setv(u,'rotation',rot)
 return meshof(u)
# Separate top and bottom access. The original OBJ has ladder stiles at these stations.
for s in [-1,1]:
 for x,z,Y,angle in [(3.4218,-14.3,10.052,90),(3.4128,-4.82,10.052,90),(9.586-(14.68-13.251)*(9.586-3.464)/7.489,14.68,10.101,50.73)]:
  u=test(796,[s*x,8.039,z],[1,(Y-8.039)/3,1],[0,angle*s,0])
  v=blocked(u,[12380,12382,12386,275957,1074,1134,1174,276022],.001)
  if v:print('ladder conflict',x,z,v);continue
  i=add(796,[s*x,8.039,z],[1,(Y-8.039)/3,1],s*angle,'59666B','fixed_ladders',False);remember(i)
 # Stanchions on OBJ stations below the overhanging deck
 for x,z in [(10.5,-21.32),(10.5,-17.32),(10.5,-14.32),(12,-12.32),(12,11.68),(12,14.68),(10.5,16.68),(10.5,20.68),(10.5,23.68)]:
  if hits(np.array([[s*x+dx,z] for dx in [-.11,.11]]),8.039) is None:continue
  l=np.array([s*x-.102,5.501,z-.1]);h=l+[.204,2.427,.2]
  if any(m[j][1][1]<7.926 and m[j][2][1]>5.504 and MultiPoint(m[j][0].reshape(-1,3)[:,[0,2]]).convex_hull.distance(Point(s*x,z))<.101 for j in nearby(l,h) if j in m):continue
  if any(np.all(l<H0) and np.all(h>L0) for t,L0,H0 in new.values()):continue
  u=clone(p[260005]);u=clone(next(u for u in p.values() if u.get('id')=='0' and u.find('data').get('upCurve')=='1' and u.get('customPartId') is None))
  u.find('data').attrib.update(length='2.429',height='.20',frontWidth='.20',backWidth='.20',upCurve='1',downCurve='1',frontSpread='0',backSpread='0',heightScale='1',heightOffset='0')
  setv(u,'position',[s*x,6.7145,z]);setv(u,'scale',[1,1,1]);setv(u,'rotation',[270,0,0])
  u.find('color').attrib.clear();u.find('color').set('hex','59666B');u.find('armor').set('value','5');u.set('ignorePhysics','true')
  i=r.add(u);tags['pillars'].append(i);remember(i)
# Launches on cross cradles: two transverse seats, keel rests on a solid block at each station.
boats={}
def launch(k,x,z,y,scale):
 t,l,h=test(k,[x,0,z],scale,[0,0,0])
 lift=y+.195-l[1];t=t+[0,lift,0];a=t,t.min((0,1)),t.max((0,1))
 if blocked(a):return False
 seats0=[]
 for dz in [-1.67,1.67]:
  sl=t[(t[:,:,2].max(1)>=z+dz-.09)&(t[:,:,2].min(1)<=z+dz+.09)]
  points=[]
  for A0,B0 in zip(sl.transpose(1,0,2),np.roll(sl,-1,axis=1).transpose(1,0,2)):
   for Z in [z+dz-.09,z+dz+.09,z+dz]:
    ix=(A0[:,2]-Z)*(B0[:,2]-Z)<0
    points.extend(A0[ix]+(B0[ix]-A0[ix])*((Z-A0[ix,2])/(B0[ix,2]-A0[ix,2]))[:,None])
  if not points:return False
  yp=np.min(np.array(points)[:,1])
  if hits(np.array([[x+u,z+dz+v] for u in [-.86,0,.86] for v in [-.1,.1]]),y) is None:return False
  if any(np.all(np.array([x-.86,y,z+dz-.1])<H0) and np.all(np.array([x+.86,yp,z+dz+.1])>L0) for t0,L0,H0 in new.values()):return False
  seats0.append((dz,yp))
 i=add(k,[x,lift,z],scale,0,'647075','boats',False);remember(i);boats[i]=[]
 for dz,yp in seats0:
  j=pad(x,z+dz,1.72,.18,y,yp+.002,'chocks','4F595D');remember(j);boats[i].append(j)
 return True
for s in [-1,1]:
 for k,x,z,y,sc in [(416,7.7,-.45,8.039,[1.08,1,1.24]),(415,11,-1.17,8.039,[.9,1,.98]),(415,11.85,-30.7,5.5,[1,1,1.1])]:
  if not any(launch(k,s*(x+dx),z+dz,y,sc) for dx,dz in [(0,0),(.45,0),(-.4,0),(.7,0),(0,.8),(0,-.8)]):print('boat miss',s*x,z)
# Closed access hatches
for x,z,y,ang in [(4.6,104,7.9,90),(1.6,96,7.85,90),(2.6,125,8.25,90),(5.8,73,7.84,90),(8.1,54,7.84,90),(7.2,29.5,8.039,90),(8.8,-20,8.039,90),(4.4,-105,5.5,90),(2.3,-98.6,5.5,90),(1.5,-127.4,5.48,90),(7.5,-74.7,5.5,90),(9.6,-45.6,5.5,90),(4.6,-60.2,5.5,90)]:
 place(315,x,z,y,ang,[.78,.86,.8],'hatches','68747A',radius=.75)
# Wall-mounted lifebuoys at source placements
for s in [-1,1]:
 for x,z,y in [(9,-16.62,7.073),(15.16,5.945,7.073),(9,23.938,7.073),(9.0,40.29,7.073),(1.5075,-67.23,7.105)]:
  i=add(1270,[s*(x+.06),y,z],[.91,.95,1],90*s,'B65C3D','lifebuoys',False);remember(i)
if __name__=='__main__':
 print({k:len(v) for k,v in tags.items()},len(r.additions))
 for i in tags['fixed_ladders']+tags['lifebuoys']+tags['chocks']:
  print(i,xyz(r.additions[i]).round(2),query(new[i],M),blocked(new[i],[i]+list(query(new[i],M))))

