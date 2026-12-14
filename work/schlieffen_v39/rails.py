from audit39 import *
from forms import orient
from collections import Counter
r=Revision(blue);p=r.parts
rail_ids=[i for i,x in p.items() if x.get('id') in ('1293','1294','1295')]
keep=[i for i in rail_ids if side(i)]
survey=set(map(int,json.loads((W/'rail_survey.json').read_text())))
assert set(rail_ids)-set(keep)==survey
db=np.load(W.parent/'schlieffen_v17_upper/stock.npz')
for k in range(1293,1296):
 a,b=(db[str(n)].reshape(-1,3) for n in [k,k+6])
 assert a[:,0].min()<-.22 and b[:,0].min()>-.06
 assert np.allclose(a.min(0)[1:],b.min(0)[1:],atol=1e-6) and np.allclose(a.max(0),b.max(0))
np.savez_compressed(W/'open_stock.npz',**{str(i):db[str(i)] for i in range(1299,1302)})
# These sloped cheek pieces are solid in the source mesh.
r.removed.update([9821,9822,9824,9825])
for i in [9820,9823]:
 q=verts(p[i])
 for j,(x,y,z) in enumerate(q):
  outer=abs(x)>4;front=z>(-5.1 if outer else -5.8)
  if not outer:
   q[j,0]=np.sign(x)*(2.22963 if front else 2.685)
   q[j,2]=-5.46146 if front else -6.15523
  if y>14.1:q[j,1]=(14.517 if front else 14.235) if outer else (14.7585 if front else 14.2365)
 r.mesh(i,q)
panels=[];pairs=[]
def wall(plan,lo,hi,id=None):
 q=np.array([[x,y,z] for x,z in plan for y in [lo,hi]])
 i=id if id else r.next_id
 u=make_child(p[274176],i,orient(q),'6B777B')
 if id:r.edits[i]=u
 else:r.add(u,memberships(r,274176))
 panels.append(i)
 return i
for s,low,high,s1,s2 in [(-1,270090,270092,274162,274163),(1,270093,270095,274176,274177)]:
 def towerpanel(a,b,h,i=None):
  x,z=a;X,Z=b
  return wall([(s*x,z),(s*X,Z),(s*(X-.055),Z),(s*(x-.055),z)],19.978,h,i)
 def interp(a,b,z):
  return (a[0]+(b[0]-a[0])*(z-a[1])/(b[1]-a[1]),z)
 a,b,c,d=(2.0928,20.88),(3.222,22.5645),(3.9555,24.342),(4.179,26.1585)
 ab=interp(a,b,21.8445);cd=interp(c,d,25.2465)
 ids=[towerpanel(a,ab,21.1785,low),towerpanel(ab,b,20.588),s1,s2,towerpanel(c,cd,20.588),towerpanel(cd,d,21.1785,high)]
 pairs.extend((i,j,k) for i,j,k in zip(ids,ids[1:],[2,4,4,4,2]))
 wall([(s*4.124,26.1585),(s*2.99,26.1585),(s*2.99,26.1035),(s*4.1169,26.1035)],20.006,21.1785)
# Aft platform includes a short exposed end beside each solid wall.
for s,ids in [(-1,[10035,10036,10037,10038]),(1,[10034,10033,10032,10039])]:
 def aft(points,top=19.734,i=None):
  return wall([(s*x,z) for x,z in points],18.334,top,i)
 def on_diag(x):return -20.3205+3*(x-1.0995)/4.4205
 a=on_diag(2.07);b=on_diag(4.527)
 aft([(2.07,a),(4.527,b),(4.428,b+.054),(2.1705,a+.189)],i=ids[0])
 aft([(4.527,b),(4.527,-17.3205),(4.428,-17.2215),(4.428,b+.054)])
 aft([(4.527,-17.3205),(5.52,-17.3205),(5.416,-17.2215),(4.428,-17.2215)])
 def edge(z):return 5.52-.0885*(z+17.3205)/1.9005
 mid=edge(-16.0185)
 aft([(5.52,-17.3205),(mid,-16.0185),(mid-.1,-16.0185),(5.416,-17.2215)],i=ids[1])
 aft([(mid,-16.0185),(5.4315,-15.42),(5.3315,-15.52),(mid-.1,-16.0185)],18.8355)
 aft([(5.4315,-15.42),(4.806,-15.42),(4.806,-15.52),(5.3315,-15.52)],18.8355)
 aft([(4.806,-15.42),(3.4035,-15.42),(3.4035,-15.52),(4.806,-15.52)],i=ids[2])
 aft([(2.565,-15.186),(4.197,-15.186),(4.197,-15.1365),(2.565,-15.1365)],19.35,ids[3])
 # Small outer deck opening running toward the mast
 ax,az=1.075,-20.27;bx,bz=2.082,a+.055
 u=clone(p[ids[0]]);u.set('id','1299')
 u.find('position').attrib.update(x=str(s*(ax+bx)/2),y='18.334',z=str((az+bz)/2))
 u.find('scale').set('z',str(np.hypot(ax-bx,az-bz)/2))
 u.find('rotation').set('y',str(np.degrees(np.arctan2(s*(bx-ax),bz-az))%360))
 r.add(u,memberships(r,ids[0]))
converted=[]
for i in sorted(survey-set(panels)-r.removed):
 u=clone(p[i]);u.set('id',str(int(u.get('id'))+6))
 r.edits[i]=u;converted.append(i)
done=r.commit(out)
gaps(done,pairs,'coamings')
for i in converted:
 assert done[i].get('id') in ('1299','1300','1301')
 assert all(np.allclose(xyz(p[i],k),xyz(done[i],k)) for k in ('position','scale','rotation'))
m=survey_mesh(done)
for y in [18.334,19.978,20.006]:
 support=section(m,[i for i,(t,l,h) in m.items() if l[1]<y-.001<h[1]],y-.001)
 for i in panels:
  if abs(m[i][1][1]-y)<1e-5:
   q=cut(m[i][0],y+.001)
   assert support.buffer(.001).covers(q),(i,q.difference(support).area)
assert all(i in keep for i,x in done.items() if x.get('id') in ('1293','1294','1295'))
report('rails',dict(unbraced=converted,side=keep,panels=panels,reclassified=sorted(survey-set(converted)),cheeks=[9820,9823]))
print('side',len(keep),'converted',len(converted),'panel',len(panels),'open',sum(x.get('id') in ('1299','1300','1301') for x in done.values()),len(done))
