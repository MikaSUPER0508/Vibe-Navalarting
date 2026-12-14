from common39 import *
from shapely import Point,LineString
r=Revision(W/'04_rails.na');p=r.parts
native=W/'05_original.na'
meshes=survey_mesh(p)
hoops=[]
def unit(v):return v/np.linalg.norm(v)
def cutback(nodes,j,d):
 a=nodes[j]
 return [a+unit(nodes[(j+delta)%len(nodes)]-a)*d for delta in [-1,1]]
for y,old,start in json.loads((W/'red_fit.json').read_text())['rings']:
 closed=start==12250
 body=section(meshes,list(range(start,start+8+int(not closed))),y).buffer(.00003)
 knots=[]
 for i in old:
  xy=verts(p[i])[:,[0,2]]
  tips=np.unique([q for q in xy if Point(q).distance(body)>.05],axis=0)
  knots.extend(tips.tolist())
 knots=np.unique(np.round(knots,6),axis=0)
 right=knots[(knots[:,0]>.10)]
 right=right[right[:,1].argsort()]
 center=np.array([0.,21.525])
 nodes=np.vstack([right[::-1]*[-1.,1.],center,right])
 if closed:
  nodes=np.vstack([cutback(nodes,0,.115),nodes[1:-1],cutback(nodes,-1,.115)])
 lines=[]
 seq=[]
 for j,(a,b) in enumerate(zip(nodes,np.roll(nodes,-1,axis=0))):
  if not closed and j==len(nodes)-1:break
  length=np.linalg.norm(b-a);t=unit(b-a);n=np.array([t[1],-t[0]])
  depth=[]
  for tip in (a,b):
   ray=LineString([tip,tip-n*1.2]);hits=ray.intersection(body)
   assert not hits.is_empty,(a,b,tip)
   depth.append(hits.distance(Point(tip)))
  depth=max(depth)+.00065
  kind,size=(1513,1.) if length<1.52 else ((1514,2.) if length<3.3 else (1515,5.))
  u=clone(orig[240012]);u.set('id',str(kind))
  mid=(a+b)/2-n*depth
  def setxyz(tag,v):u.find(tag).attrib.update({k:str(round(float(m),9)) for k,m in zip('xyz',v)})
  setxyz('position',(mid[0],y,mid[1]));setxyz('scale',(length/size,.8,depth/.15))
  setxyz('rotation',(0,np.degrees(np.arctan2(n[0],n[1]))%360,0))
  if j<len(old):
   i=old[j];u.set('instanceId',str(i));r.edits[i]=u
  else:i=r.add(u,memberships(r,old[0]))
  seq.append(i);lines.append([depth,length])
 r.removed.update(old[len(seq):])
 print(y,len(seq),np.max(lines,axis=0),np.min(lines,axis=0))
 hoops.append([y,seq,start])
c=r.commit(native)
report('original_rings',hoops)
def validate(c):
 db=np.load(W/'stock.npz')
 results=[]
 for y,seq,start in hoops:
  closed=start==12250
  body=section(meshes,list(range(start,start+8+int(not closed))),y)
  tips=[];anchors=[];ds=[]
  for i in seq:
   x=c[i];k=x.get('id');assert k in ('1513','1514','1515')
   size={'1513':1,'1514':2,'1515':5}[k]
   feet=np.array([[a,0,0] for a in np.linspace(-size/2,size/2,size+1)])
   ts=stock(x,feet[[0,-1]]+[0,0,.15])[:,[0,2]]
   tips.append(ts)
   roots=stock(x,feet)[:,[0,2]]
   for pt in roots:anchors.append(Point(pt).distance(body))
   ds.append(LineString(ts).distance(body))
   assert np.max(stock(x,db[k])[:,:,1])<y+.018
  joins=[np.min(np.linalg.norm(a[:,None]-b[None,:],axis=2)) for a,b in zip(tips,tips[1:]+tips[:int(closed)])]
  print('readback',len(anchors),max(anchors),max(joins),min(ds))
  assert max(anchors)<.001 and max(joins)<.001 and min(ds)>.07
  results.append(dict(y=y,posts=len(anchors),max_tip_gap=max(joins),max_root_gap=max(anchors),min_offset=min(ds)))
 report('native_fit',results)
validate(c)
