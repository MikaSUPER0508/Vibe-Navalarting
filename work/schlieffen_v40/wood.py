from core40 import *
r=Revision(a3);p=r.parts
def axis(v):
 return min([1,2,4],key=lambda b:np.max(np.linalg.norm((v-v[np.arange(8)^b])[:,[0,2]],axis=1)))
def thickness(v,b):
 return np.abs(v[:,1]-v[np.arange(8)^b,1])
def validate(v):
 base.check_forward(0,*ng.mesh(ng.make_vertex_hull(0,v,decimals=7)))
def mesh(i,v):
 try:validate(v)
 except (ValueError,AssertionError):
  for idx in ([0,1,4,5,2,3,6,7],[0,4,2,6,1,5,3,7],[0,2,1,3,4,6,5,7]):
   try:z=orient(v[list(idx)]);validate(z);v=z;break
   except (ValueError,AssertionError):pass
  else:raise ValueError(i)
 r.mesh(i,v)
wood=[];structural=[];raised=[];stairs=[]
for i,x in p.items():
 if color(x)=='786A5D':
  v=verts(x);b=axis(v);other=v[np.arange(8)^b];delta=thickness(v,b)
  assert min(delta)>.00995
  top=v[:,1]>other[:,1]
  assert top.sum()==4
  if x.get('ignorePhysics')=='true':
   wood.append(i)
   if max(delta)<.0101:continue
   if abs(v[:,1].min()-12.746)<.0001:v[~top,1]=12.768
   else:v[top,1]=other[top,1]+.01
   mesh(i,v)
  else:
   # Only the top centimetre is wood. Preserve original lower shell, exterior curve and attachment stations.
   assert min(delta)>.10
   above=np.where(top[:,None],v,other);below=np.where(top[:,None],other,v)
   mid=above+(below-above)*(.01/delta[:,None])
   foundation=np.where(top[:,None],mid,below)
   finish=np.where(top[:,None],above,mid)
   mesh(i,foundation)
   u=r.edits[i];col=u.find('color')
   col.attrib.pop('deckType',None);col.set('hex','707B7F')
   u=make_child(x,r.next_id,finish,'786A5D');u.set('ignorePhysics','true')
   j=r.add(u,memberships(r,i))
   wood.append(j);structural.append((i,j))
 elif x.get('id')=='701' and color(x)=='707B7F':
  v=verts(x)
  if abs(v[:,1].max()-12.746)<.00002:
   v[abs(v[:,1]-12.746)<.00003,1]=12.768;r.mesh(i,v);raised.append(i)
 elif i in [62077,62078,62079,62085,62086,62087]:
  u=clone(x);setv(u,'position',xyz(x)-[0,.018,0]);r.edits[i]=u;stairs.append(i)
for i in (42059,270471,270472):
 v=verts(r.edits[i]);y=v[:,1].min()
 if i==42059:
  v[v[:,1]>y+.005,1]=12.768;v[abs(v[:,1]-12.768)<.0001,1]=12.768
  v[[k for k,a in enumerate(verts(r.edits[i])) if a[1]<y+.005],1]=12.578
 else:
  v[v[:,1]<y+.005,1]=12.623
  v[v[:,1]>12.77,1]=12.778
  v[np.abs(v[:,0])<4.51,0]=np.sign(v[np.abs(v[:,0])<4.51,0])*4.5105
 raised.append(part(r,v,42046))
c=r.commit(final)
errors=[]
for i in wood:
 v=verts(c[i]);errors.append(max(abs(thickness(v,axis(v))-.01)))
 assert c[i].get('ignorePhysics')=='true'
print('wood',len(wood),'bases',len(structural),'max',max(errors),'adjusted',len(raised))
assert max(errors)<.00005 and set(wood)=={i for i,x in c.items() if color(x)=='786A5D'}
gaps(c,[(i,j,4) for i,j in structural],'wood_contacts')
for i,j in structural:
 assert max(base.best_vertex_gap(verts(p[i]),np.vstack([verts(c[i]),verts(c[j])])))<.00001
n,bad=supports(c);assert not bad
log('wood',dict(wood=wood,structural=structural,max_error_m=max(errors),raised=raised,stairs=stairs,posts=n))
