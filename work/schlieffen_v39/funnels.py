from common39 import *
r=Revision(red);p=r.parts
src=source_hull()
v=np.concatenate([t.reshape(-1,3) for t in src.values()])
def profile(z,y):
 a=np.unique(v[(v[:,0]>=0)&(v[:,0]<=3.01)&(abs(v[:,1]-y)<1e-5)&(abs(v[:,2]-z)<5.7)][:,[0,2]],axis=0)
 return a[a[:,1].argsort()]
def mirror(a):return np.vstack([a,a[-2:0:-1]*[-1,1]])
def orient(quads):
 for j in (0,2,1,3):
  a,b,c,d=np.roll(np.arange(4),j)
  for lo,hi in [(0,1),(1,0)]:
   q=quads[[2*a+lo,2*b+lo,2*a+hi,2*b+hi,2*d+lo,2*c+lo,2*d+hi,2*c+hi]]
   if q[:4,2].mean()<=q[4:,2].mean():continue
   try:base.check_forward(0,*ng.mesh(ng.make_vertex_hull(0,q,decimals=8)))
   except (AssertionError,ValueError):continue
   return q
 raise ValueError(quads)
def build(a,b,baseid,cap):
 ids=[]
 for j in range(26):
  k=(j+1)%26
  q=[]
  for arr,m,low,high in [(a,j,23.038,23.0385),(a,k,23.038,23.0385),(b,k,23.3825,23.4165),(b,j,23.3825,23.4165)]:
   if not cap:low,high=22.629,25.5795
   x,z=arr[m];q.extend([[x,low,z],[x,high,z]])
  q=orient(np.array(q))
  if j<14:
   i=baseid+j*2;r.mesh(i,q)
  else:
   i=r.next_id;r.add(make_child(p[baseid],i,q,color(orig[baseid])),memberships(r,baseid))
  ids.append(i)
 return ids
cases=[]
for start,rim,z,grille in [(43000,250001,12.30375,range(43082,43091)),(43172,250043,-9.747,range(43248,43255))]:
 a=profile(z,23.0385);b=profile(z,23.4165);d=profile(z,25.5795)
 c=np.array([q for q in d if abs(q[0]-.0255)>.0001 and np.min(np.linalg.norm(b-q,axis=1))>.001])
 assert len(a)==len(b)==len(c)==14
 body=list(range(start,start+13))
 for i in body:
  q=verts(p[i]);q[q[:,1]>22,1]=22.629;r.mesh(i,q)
 outer=build(mirror(a),mirror(b),rim,True)
 inner=build(mirror(b),mirror(c),rim+1,False)
 core=[]
 def chord(point):
  x,z=point
  return [[s*max(x,.000075),y,z] for y in (22.629,23.0745) for s in (-1,1)]
 for e,f in zip(c,c[1:]):
  q=np.array(chord(f)+chord(e))
  core.append(r.add(make_child(p[rim+1],r.next_id,q,color(p[rim+1])),memberships(r,rim+1)))
 for i in grille:
  q=verts(p[i]);q[q[:,1]<23.1,1]=23.0745;r.mesh(i,q)
 cases.append(dict(body=body,cap=outer,tube=inner,core=core,grille=list(grille)))
restore(r,'0000FF','FFFF00')
done=r.commit(blue)
m=survey_mesh(done)
db=np.load(W.parent/'schlieffen_v36/upper_stock.npz')
for case in cases:
 body,cap,tube,core,grille=case.values()
 for a in (tube,cap):assert base.ring_joint(done,a)<.001
 gaps(done,[(a,b,4) for arr in (core,body) for a,b in zip(arr,arr[1:])],'stack'+str(body[0]))
 solid=section(m,body,22.628)
 foot=section(m,tube+core,22.63).buffer(.00015)
 assert solid.buffer(.001).covers(foot)
 print(foot.geom_type,foot.area,[Polygon(q).area for q in foot.interiors][:10]);assert foot.geom_type=='Polygon' and not foot.interiors
 for i in grille:assert Polygon(verts(done[i])[:,[0,2]]).convex_hull.intersects(foot)
 a=np.vstack([verts(done[i]) for i in cap]);b=np.vstack([verts(done[i]) for i in body])
 assert abs(a[:,1].min()-b[:,1].max()-.409)<1e-5
 assert max(base.best_vertex_gap(a[a[:,1]==a[:,1].min()]*[1,0,1],b*[1,0,1]))<.001
 for h in (23.045,23.16,23.38):
  ring=section(m,cap,h).buffer(.00005)
  assert ring.geom_type=='Polygon' and len(ring.interiors)==1
 tube_top=section(m,tube,23.5).buffer(.00015)
 for i in cap:
  v=verts(done[i]);assert all(tube_top.buffer(.001).covers(Polygon(v[v[:,1]>23.3][:,[0,2]]).convex_hull) for _ in [0])
 case['groove_m']=float(a[:,1].min()-b[:,1].max())
 print(case['groove_m'],solid.area,foot.area)
report('stack_results',cases)
