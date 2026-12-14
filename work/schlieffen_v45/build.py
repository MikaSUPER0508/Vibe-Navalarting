from render import *
from collections import defaultdict
colors=['','10151A','283137','65757B','F9F9F4']
mask=np.load('visibility.npy')
seen=defaultdict(list)
for s,img in zip([-1,1],mask):
 vals,counts=np.unique(img,return_counts=True)
 for n,count in zip(vals,counts):
  if n:seen[int(n//256)].append((s,int(n%256-1),int(count)))
def polygons(g):
 if g.geom_type=='Polygon':
  if g.area>.000001:yield g
 elif hasattr(g,'geoms'):
  for a in g.geoms:yield from polygons(a)
def divide(g):
 for q in polygons(g):
  q=q.simplify(.00012)
  if len(q.exterior.coords)<=5 and q.convex_hull.area-q.area<1e-8 and not q.interiors:
   yield q;continue
  a=list(sh.constrained_delaunay_triangles(q).geoms)
  while a:
   b=a.pop()
   for j,d in enumerate(a):
    u=b.union(d)
    if u.geom_type=='Polygon' and abs(u.area-u.convex_hull.area)<1e-8 and len(u.exterior.coords)==5:
     yield u;a.pop(j);break
   else:yield b
patches={};skip=Counter();errors=[]
def put(i,s,k,q,abc):
 if q.area<.006:return
 exact=abc.ndim==3
 if q.area<.002:skip['small']+=q.area;return
 a=np.array(q.exterior.coords[:-1])
 if len(a)==3:
  a=np.roll(a,-np.argmax(np.linalg.norm(np.roll(a,-1,axis=0)-a,axis=1)),axis=0)
  tip=a[0].copy()
  a=np.vstack((a,tip+(a[2]-tip)*.0002/np.linalg.norm(a[2]-tip)))
  a[0]=tip+(a[1]-tip)*.0002/np.linalg.norm(a[1]-tip)
 if len(a)!=4:skip['invalid']+=q.area;return
 if exact:
  orig=abc.reshape(-1,3)
  I=np.linalg.norm(a[:,None]-orig[None,:,[2,1]],axis=2).argmin(1)
  x=orig[I,0];diag=[u for u in abc[0] if np.min(np.linalg.norm(abc[1]-u,axis=1))<1e-7]
 else:x=np.c_[a,np.ones(4)]@abc
 v=np.array([[X+s*off,y,z] for X,(z,y) in zip(x,a) for off in [-.00032,.006]])
 try:
  opts=[]
  for j in range(8):
   b,d,e,h=np.roll(np.arange(4)[::1 if j<4 else -1],j%4)
   if exact and min(np.linalg.norm(orig[I[b]]-point) for point in diag)>.00001:continue
   if abs(a[b,1]-a[d,1])<.000001:continue
   for l,t in [(0,1),(1,0)]:
    qv=v[[2*b+l,2*d+l,2*b+t,2*d+t,2*h+l,2*e+l,2*h+t,2*e+t]]
    if qv[:4,2].mean()-qv[4:,2].mean()<.000001:continue
    n=np.cross(qv[1]-qv[0],qv[2]-qv[0])
    if n[2]>0 and n@(qv[0]-qv[4])>0:opts.append((abs(n[2]),qv))
  w=max(opts,key=lambda it:it[0])[1]
 except (AssertionError,ValueError):skip['fallback' if exact else 'orientation']+=q.area;return
 u=make_child(p[i],r.next_id,w,colors[k]);u.set('ignorePhysics','true');u.find('color').attrib.pop('deckType',None)
 n=r.add(u,memberships(r,i));patches[n]=(i,s,k)
def paint(i,u):
 if color(u) not in ['6B777B','727D81','707B7F','5E6B6F','5C676B','6F7275','68747A','707F88','6C767A','859299','566065']:return
 v,f=ng.mesh(u)
 if v[:,1].max()<1.041 or v[:,1].min()<1.03 or v[:,1].min()>29:return
 if u.get('id')=='0':
  if max(abs(xyz(u)[2]),0)>100:return
  vote=Counter()
  for s,j,n in seen[i]:
   z,y=v[f[2*j:2*j+2]].mean((0,1))[[2,1]]
   for k,g in F[s].items():
    if g.contains(Point(z,y)):vote[k]+=n
  if vote and vote.most_common()[0][1]>8:
   u=r.edits[i]=clone(u);u.find('color').set('hex',colors[vote.most_common()[0][0]])
  return
 plans=[];score=Counter()
 for s,j,n in seen[i]:
  if j>=6:continue
  ts=v[f[j*2:j*2+2]]
  qs=[Polygon(t[:,[2,1]]) for t in ts]
  face=qs[0].union(qs[1])
  if face.area<.002 or n<max(1,face.area*169*.025):continue
  # Skip inner faces, including the hidden returns of round walls.
  if ts[:,:,0].mean()*s<-.01:continue
  if 131<xyz(u)[2]<137 and 5.5<xyz(u)[1]<8.55:
   if max(abs(v[:,0])) < 3.08-.23*(xyz(u)[2]-134)+.36*(xyz(u)[1]-6.5)-.26:continue
  if color(u)=='6F7275':
   if abs(ts[:,:,0].mean())<abs(xyz(u)[0]):continue
   if np.ptp(ts[:,:,2])>1.5 and np.ptp(ts[:,:,0])<.5:continue
  if 131<ts[:,:,2].mean()<137 and ts[:,:,1].mean()>5 and n<face.area*169*.35:continue
  vs=ts.reshape(-1,3);A=np.c_[vs[:,[2,1]],np.ones(6)]
  abc=np.linalg.lstsq(A,vs[:,0],rcond=None)[0]
  flat=np.max(abs(A@abc-vs[:,0]))<.00028
  ratio=min(1,n/(face.area*169))
  for k,g in F[s].items():
   q=g.intersection(face)
   if q.area<.00001:continue
   score[k]+=ratio*q.area
   if q.area<.004:continue
   if not flat and abs(q.area-face.area)<.00000001 and face.geom_type=='Polygon' and len(face.exterior.coords)==5 and abs(face.convex_hull.area-face.area)<1e-8 and q.area>.015:
    plans.append((s,k,face,ts,ratio))
   elif flat:plans.append((s,k,q,abc,ratio))
   else:
    for t,b in zip(ts,qs):
     if b.area<1e-6:continue
     plans.append((s,k,q.intersection(b),np.linalg.solve(np.c_[t[:,[2,1]],np.ones(3)],t[:,0]),ratio))
 if not score:return
 costs=Counter()
 for s,m,g,abc,ratio in plans:
  if g.area*ratio>.012:costs[m]+=1
 k=max(score,key=lambda z:score[z]/sum(score.values())+.4*costs[z])
 u=r.edits[i]=clone(u);u.find('color').set('hex',colors[k])
 for s,m,g,abc,ratio in plans:
  if m==k or ratio<.09 or g.area*ratio<.012 or (g.area<.04 and sum(score.values())<.15):continue
  if abc.ndim==3:
   n=len(patches);put(i,s,m,g,abc)
   if n==len(patches):
    for t in abc:put(i,s,m,Polygon(t[:,[2,1]]),np.linalg.solve(np.c_[t[:,[2,1]],np.ones(3)],t[:,0]))
  else:
   for q in divide(g):put(i,s,m,q,abc)
for i in seen:paint(i,p[i])
print('edited',len(r.edits),'added',len(patches),'skipped',skip,flush=True)
out=K/'Schlieffen_V45.na'
c=r.commit(out)
assert all(c[i].get('ignorePhysics')=='true' for i in patches)
print('count',len(c),Counter(color(c[i]) for i in r.edits),flush=True)
(K/'patches.json').write_text(json.dumps(patches))
idx=raster(c,24)
hidden=set(patches)-set(np.unique(idx//256).tolist())
for i in hidden:
 del patches[i];del r.additions[i]
for k in r.membership:r.membership[k]=[i for i in r.membership[k] if i not in hidden]
c=r.commit(out)
print('culled',len(hidden),len(patches),len(c),flush=True)
(K/'patches.json').write_text(json.dumps(patches))
idx=raster(c,24);np.save('result.npy',idx);view(c,idx,'paint')

