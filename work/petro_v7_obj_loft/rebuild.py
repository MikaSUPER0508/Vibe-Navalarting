from pathlib import Path
import sys,json,copy,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
from scipy.sparse import coo_matrix,diags,vstack
from scipy.sparse.linalg import lsqr
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,triangulate
import source as S
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
HULL='687C88';UNDER='70513A';WOOD='675B4A';BANDS=np.array([-.1,.2,.5,.8,1.1,1.4]);PAL=['765D43','7B6B50','7A7764','748079','6D7E84'];CUT=-78.744003
root=E.parse(D/'input.na').getroot();ship=root.find('ship');current={int(e.get('instanceId')):e for e in ship.findall('part')};old=json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'));oldmeta={p['instanceId']:p for p in old}
for p in old:p['v']=N.read701(current[p['instanceId']])
parts=[];keep=set(current)-set(oldmeta);removed=set();left=[];edited=[]
# The marked chine may be softened, while the accepted aft cap stays
# byte-for-byte unchanged. A shared displacement field moves both sides
# of each old seam together and fades out before the cap and repair join.
aft_nodes={};cap_nodes=set()
for p in old:
 if p['v'][:,2].min()<-110.:
  cap_nodes.update((round(float(y),6),round(float(z),6)) for x,y,z in p['v'])
for p in old:
 if p['group'] in ['Deck perimeter','Single main deck']:continue
 for x,y,z in p['v']:
  key=(round(float(y),6),round(float(z),6))
  if key not in aft_nodes:
   weight=S.smoothstep((z+110.)/5.)*(1-S.smoothstep((z+85.)/(CUT+85.)))
   aft_nodes[key]=weight*(S.fair_width(y,z)-S.width(y,z)) if weight>0 and .65<y<2.65 and key not in cap_nodes else 0.
keys=list(aft_nodes);positions=np.array(keys);displacements=np.array([aft_nodes[k] for k in keys]);node_index={k:i for i,k in enumerate(keys)};edges=[]
for p in old:
 if p['group'] in ['Deck perimeter','Single main deck']:continue
 q=p['v'][[0,2,6,4],1:]
 for a,b in zip(q,np.roll(q,-1,axis=0)):
  if max(a[1],b[1])<-110. or min(a[1],b[1])>CUT or max(a[0],b[0])<.65 or min(a[0],b[0])>2.65:continue
  length=np.linalg.norm(b-a)
  if length>.001:edges.append((length,a,b))
for length,a,b in sorted(edges,key=lambda e:e[0],reverse=True):
 delta=b-a;t=(positions-a)@delta/(length*length);distance=np.linalg.norm(positions-a-t[:,None]*delta,axis=1);mask=(t>0)&(t<1)&(distance<.0002)
 ia=node_index[(round(float(a[0]),6),round(float(a[1]),6))];ib=node_index[(round(float(b[0]),6),round(float(b[1]),6))];displacements[mask]=(1-t[mask])*displacements[ia]+t[mask]*displacements[ib]
for key in cap_nodes:
 if key in node_index:displacements[node_index[key]]=0.
for p in old:
 if p['group'] in ['Deck perimeter','Single main deck']:continue
 v=p['v'];d=np.array([displacements[node_index[(round(float(y),6),round(float(z),6))]] for x,y,z in v])
 if max(abs(d))<.00001:continue
 v[:,0]+=np.sign(v[:,0])*d;p['v']=v;edited.append(p['instanceId'])
def polygons(g):
 if g.is_empty:return []
 if g.geom_type=='Polygon':return [g]
 return [p for x in getattr(g,'geoms',[]) for p in polygons(x)]
def native(q):
 q=np.array(q,float)
 if len(q)==3:q=np.vstack([q,(q[0]+q[2])/2])
 assert len(q)==4
 v=np.array([q[0],q[0]*[-1,1,1],q[1],q[1]*[-1,1,1],q[3],q[3]*[-1,1,1],q[2],q[2]*[-1,1,1]])
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 return v
def add(v,label,group,color,**meta):
 triangle=max(abs(np.array(v)[4]-(np.array(v)[0]+np.array(v)[6])/2))<1e-9
 v=np.round(np.array(v)*8192)/8192
 if triangle:v[4]=(v[0]+v[6])/2;v[5]=(v[1]+v[7])/2;meta['native_triangle']=True
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 if N.volume(v)>1e-8:parts.append(dict(v=v,label=label,group=group,color=color,**meta))
def rings(g,tolerance=.000001):
 for p in polygons(g):
  if p.area<1e-9:continue
  q=np.array(p.simplify(tolerance,preserve_topology=True).exterior.coords)[:-1]
  if len(q)<=4 and p.convex_hull.area-p.area<1e-6:yield q;continue
  tt=[t for t in triangulate(p) if p.covers(t.representative_point())]
  while tt:
   t=tt.pop(0);best=None
   for j,u in enumerate(tt):
    if t.boundary.intersection(u.boundary).length<1e-7:continue
    g=t.union(u);v=np.array(g.exterior.coords)[:-1]
    if len(v)==4 and g.convex_hull.area-g.area<1e-8:
     ratio=max(g.bounds[2]-g.bounds[0],g.bounds[3]-g.bounds[1])/max(min(g.bounds[2]-g.bounds[0],g.bounds[3]-g.bounds[1]),.01)
     if best is None or ratio<best[0]:best=(ratio,j,v)
   if best is None:yield np.array(t.exterior.coords)[:3]
   else:_,j,v=best;tt.pop(j);yield v

# Retain the approved aft shape from the user's save. Only pieces crossing
# the forebody repair boundary are clipped; the stern cap is never rebuilt.
aft=box(-20,-130,20,CUT)
for p in old:
 v=p['v'];i=p['instanceId'];lo,hi=v[:,2].min(),v[:,2].max()
 if hi<=CUT+.0001:
  keep.add(i);left.append(p);continue
 removed.add(i)
 if lo>=CUT-.0001:continue
 if p['group'] in ['Deck perimeter','Single main deck']:
  raise ValueError(('Unexpected deck boundary',i,lo,hi))
 for t in v[N.F[[6,7]]]:
  proj=Polygon(t[:,1:]);clip=proj.intersection(aft)
  if proj.area<1e-10:continue
  coef=np.linalg.solve(np.c_[t[:,1:],np.ones(3)],t[:,0])
  for yz in rings(clip):
   x=np.c_[yz,np.ones(len(yz))]@coef
   add(native(np.c_[x,yz]),'Original aft boundary trimmed only at repair join',p['group'],p['color'],zone='aft_join',original_instanceId=i)

# The join follows the actual retained face cross-section, rather than a
# separately sampled approximation of it.
join_segments=[]
aft_tri=[]
for p in old:
 if p['group'] in ['Deck perimeter','Single main deck']:continue
 for t in p['v'][N.F[[6,7]]]:
  if Polygon(t[:,1:]).area>1e-9 and t[:,2].min()<=CUT and t[:,2].max()>=CUT-.3:aft_tri.append(t)
  if t[:,2].min()>CUT+.0002 or t[:,2].max()<CUT-.0002:continue
  yz=Polygon(t[:,1:])
  if yz.area<1e-9:continue
  hit=yz.intersection(LineString([(-20,CUT),(20,CUT)]))
  for line in S.lines(hit):
   if line.geom_type!='LineString' or line.length<1e-7:continue
   a,b=np.array(line.coords)[:,0].min(),np.array(line.coords)[:,0].max();coef=np.linalg.solve(np.c_[t[:,1:],np.ones(3)],t[:,0]);join_segments.append((a,b,*coef))
def join_width(y):
 xs=[a*y+b*CUT+c for lo,hi,a,b,c in join_segments if lo-1e-5<=y<=hi+1e-5]
 return max(xs) if xs else S.fair_width(y,CUT)
def join_slope(y):
 values=[]
 for t in aft_tri:
  if Polygon(t[:,1:]).buffer(.00002).covers(Point(y,CUT-.05)):
   a,b,c=np.linalg.solve(np.c_[t[:,1:],np.ones(3)],t[:,0]);values.append((a*y+b*(CUT-.05)+c,b))
 return max(values)[1] if values else (S.fair_width(y,CUT)-S.fair_width(y,CUT-.05))/.05

# A bounded projection is essential at the flared stem: independently
# clamping every grid corner creates crossed faces and long deck-covering
# solids. Intersect the cells with the actual silhouette instead.
core=S.CORE.simplify(.002,preserve_topology=True).intersection(box(-20,CUT,20,120))
Z=np.unique(np.r_[CUT,CUT+1.,-74.,-68.,-60.,-50.,-40.,-30.,-20.,-10.,0.,10.,20.,30.,40.,50.,60.,68.,76.,84.,92.,98.,102.5,103.6,104.75,105.9,107.,108.,110.,112.,114.,116.,118.,S.DECK_ENDS[1],S.BODY_ENDS[1],S.ZD[(S.ZD>=CUT)&(S.ZD<102.5)]])
Z=Z[(Z>=CUT)&(Z<=S.BODY_ENDS[1])];Z=np.array([z for k,z in enumerate(Z) if k==0 or z-Z[k-1]>.09])
if Z[-1]<S.BODY_ENDS[1]-.001:Z=np.r_[Z,S.BODY_ENDS[1]]
K=[]
for z in Z:
 bot,top,_=S.section(float(min(z,S.BODY_ENDS[1]-.000001)));K.append(S.knuckle(float(min(z,S.BODY_ENDS[1]-.000001)),1.4,top))
K=np.array(K);top=np.array([S.deck(z)-.1 for z in Z]);cap=Polygon(list(zip(K,Z))+list(zip(top[::-1],Z[::-1]))).buffer(0)
anchor_z=np.array([102.5,103.6,104.75,105.9,107.]);anchor_lower=np.array([S.deck(z)-2.3 for z in anchor_z]);anchor_region=Polygon(list(zip(anchor_lower,anchor_z))+[(20.,107.),(20.,102.5)])
body=core.difference(cap).difference(anchor_region)
cells=[]
Y=np.array([-8.04451,-7.8,-7.3,-6.4,-5.2,-3.8,-2.3,-.8,-.1,.2,.5,.8,1.1,1.4,3.2,5.,6.3,8.])
join_y=np.unique(np.r_[Y,[(lo+0.) for lo,hi,*_ in join_segments],[(hi+0.) for lo,hi,*_ in join_segments]])
for a,b in zip(Z,Z[1:]):
 local_y=join_y if a<-74.-.0001 else Y
 for low,high in zip(local_y,local_y[1:]):
  if a>=108.-.0001:continue
  domain=body.intersection(box(low,a,high,b))
  for q in rings(domain,.002):
   group,color=('Hull below waterline',UNDER) if high<=-.1+.0001 else (('Waterline 5 layers',PAL[int(np.clip(np.searchsorted(BANDS,(low+high)/2)-1,0,4))]) if high<=1.4+.0001 else ('Hull above waterline',HULL))
   cells.append(dict(q=q,group=group,color=color,zone='source_layers',station=[float(a),float(b)],height=[float(low),float(high)]))
 if a<108.-.0001:
  for q in rings(core.intersection(cap).difference(anchor_region).intersection(box(-20,a,20,b)),.0002):cells.append(dict(q=q,group='Hull above waterline',color=HULL,zone='flat_upper_band',station=[float(a),float(b)]))
for a,b in zip(anchor_z,anchor_z[1:]):
 rows=[np.array([[S.deck(z)-d,z] for d in [2.3,1.25,.1]]) for z in [a,b]]
 for j in [0,1]:
  q=np.array([rows[0][j],rows[1][j],rows[1][j+1],rows[0][j+1]])
  cells.append(dict(q=q,group='Hull above waterline',color=HULL,zone='simple_anchor',station=[float(a),float(b)],anchor_level=j))

# Diagonal bow frames follow the raked stem. Each layer approaches it as
# a whole quad, so its final face cannot turn into a stretched triangular
# fin between an upright grid line and the sloping silhouette.
kline=LineString(list(zip(K,Z))).intersection(core);kend=kline.bounds[3]
for ta,tb in zip(np.linspace(0,1,9),np.linspace(0,1,9)[1:]):
 rows=[]
 for t in [ta,tb]:
  row=[]
  for y in [-8.0445,-7.8,-7.3,-6.4,-5.2,-3.8,-2.3,-.8,-.1,.2,.5,.8,1.1,1.4,3.2,5.,6.3]:
   end=S.stem_limits(round(y,8))[1];row.append([y,108.+t*(end-108.)])
  z=108.+t*(kend-108.);row.append([float(np.interp(z,Z,K)),z]);z=108.+t*(S.DECK_ENDS[1]-108.);row.append([S.deck(z)-.1,z]);rows.append(np.array(row))
 for j in range(len(rows[0])-1):
  q=np.array([rows[0][j],rows[1][j],rows[1][j+1],rows[0][j+1]])
  group,color=('Hull below waterline',UNDER) if j<8 else (('Waterline 5 layers',PAL[j-8]) if j<13 else ('Hull above waterline',HULL))
  cells.append(dict(q=q,group=group,color=color,zone='diagonal_bow',station=[float(ta),float(tb)],bow_level=j))

def point_x(y,z):
 b,t,_=S.section(float(z));y=float(np.clip(y,b,t));x=S.fair_width(y,z)
 blend=S.smoothstep((z-CUT-1.)/5.)
 if z<CUT+6:x=(1-blend)*(join_width(y)+(z-CUT)*join_slope(y))+blend*x
 if abs(z+74.)<.0001:
  # Extra join vertices land on the far edge of the same coarse face.
  k=int(np.clip(np.searchsorted(Y,y)-1,0,len(Y)-2));a,b=Y[k:k+2]
  xa=(1-blend)*(join_width(a)+(z-CUT)*join_slope(a))+blend*S.fair_width(a,z);xb=(1-blend)*(join_width(b)+(z-CUT)*join_slope(b))+blend*S.fair_width(b,z);x=float(np.interp(y,[a,b],[xa,xb]))
 if 102.5-.000001<=z<=107.+.000001 and y>=S.deck(z)-2.3-.000001:
  lower,floor,top=S.deck(z)-2.3,S.deck(z)-1.25,S.deck(z)-.1
  outside=float(np.interp(z,[102.5,107.],[S.width(S.deck(102.5)-.1,102.5),S.width(S.deck(107.)-.1,107.)]))
  rim=min(S.width(top,z),outside);floor_x=S.width(floor,z)
  x=float(np.interp(y,[lower,floor,top],[S.width(lower,z),floor_x,rim]))
 # The foremost silhouette closes on the center plane. An isolated query
 # on the other original triangle must not turn it into a blunt ledge.
 if z>110. and abs(z-S.stem_limits(round(y,8))[1])<.01 and y<S.deck(z)-.36:x=0.
 return max(0.,x)
node_table={}
def xyz(yz):
 out=[]
 for y,z in yz:
  key=(round(float(y),7),round(float(z),7))
  if key not in node_table:node_table[key]=np.array([point_x(*key),*key])
  out.append(node_table[key])
 return np.array(out)
def angle(q):
 if len(q)<4:return 0.
 a=np.cross(q[1]-q[0],q[2]-q[0]);b=np.cross(q[2]-q[0],q[3]-q[0]);la,lb=np.linalg.norm(a),np.linalg.norm(b)
 if min(la,lb)<max(la,lb)*.01:return 0.
 return float(np.degrees(np.arccos(np.clip(a@b/max(la*lb,1e-15),-1,1))))
# A boundary may have a T junction after clipping. Use one straight 3-D
# edge on both sides; independent source samples at its middle can open a
# visible crack even when the projected outlines meet perfectly.
for c in cells:
 for p in c['q']:
  if .499<=p[0]<.5 and p[1]>=CUT+1.-.0001:p[0]=.5
 xyz(c['q'])
edge_candidates=[]
for c in cells:
 q=c['q']
 for a,b in zip(q,np.roll(q,-1,axis=0)):
  length=np.linalg.norm(b-a)
  if length>.0001 and not(abs(a[1]-CUT)<.0001 and abs(b[1]-CUT)<.0001):edge_candidates.append((length,a,b))
for length,a,b in sorted(edge_candidates,key=lambda e:e[0],reverse=True):
 aa=node_table[(round(float(a[0]),7),round(float(a[1]),7))];bb=node_table[(round(float(b[0]),7),round(float(b[1]),7))];delta=b-a
 for key,p in node_table.items():
  t=float((p[1:]-a)@delta/(length*length))
  if .000001<t<.999999 and np.linalg.norm(p[1:]-(a+t*delta))<.00001:p[0]=(1-t)*aa[0]+t*bb[0]
def refine(q,limit,depth=0,max_depth=3):
 if len(q)!=4 or depth>=max_depth or min(angle(q),angle(np.roll(q,1,axis=0)))<=limit:return [q]
 e=(q+np.roll(q,-1,axis=0))/2;c=q.mean(0)
 return [child for sub in [np.array([q[0],e[0],c,e[3]]),np.array([e[0],q[1],e[1],c]),np.array([c,e[1],q[2],e[2]]),np.array([e[3],c,e[2],q[3]])] for child in refine(sub,limit,depth+1,max_depth)]
for c in cells:
 q=xyz(c.pop('q'));group,color=c.pop('group'),c.pop('color')
 if c['zone']=='simple_anchor' and len(q)==4 and min(angle(q),angle(np.roll(q,1,axis=0)))>12.:
  if angle(np.roll(q,1,axis=0))<angle(q):q=np.roll(q,1,axis=0)
  for child in [q[[0,1,2]],q[[0,2,3]]]:add(native(child),'Simple planar anchor pocket',group,color,surface_warp=0.,**c)
  continue
 for child in refine(q,10. if group=='Hull below waterline' else 7.,max_depth=1 if c['zone']=='simple_anchor' else 3):
  cc=dict(c);cc['surface_warp']=min(angle(child),angle(np.roll(child,1,axis=0)))
  if len(child)==4 and angle(np.roll(child,1,axis=0))<angle(child):child=np.roll(child,1,axis=0)
  add(native(child),'Layered original OBJ side',group,color,**cc)

# Final shared-edge pass also covers the midpoints introduced by local
# bilinear refinement. Snap both mirrored sides to the same quantized
# edge, rather than leaving millimetre-wide seams at T junctions.
nodes={};outer=[];edges=[]
for p in parts:
 v=p['v'];ids=[0,2,6,4] if v[[0,2,6,4],0].mean()>0 else [1,3,7,5];q=v[ids];outer.append(q)
 for x,y,z in q:nodes[(round(float(y),7),round(float(z),7))]=float(x)
 for a,b in zip(q,np.roll(q,-1,axis=0)):
  length=np.linalg.norm(b[1:]-a[1:])
  if length>.0001 and not(abs(a[2]-CUT)<.0001 and abs(b[2]-CUT)<.0001):edges.append((length,a[1:],b[1:]))
keys=list(nodes);yz=np.array(keys);xx=np.array([nodes[k] for k in keys]);indices={key:i for i,key in enumerate(keys)}
for _ in range(2):
 for length,a,b in sorted(edges,key=lambda e:e[0],reverse=True):
  delta=b-a;t=(yz-a)@delta/(length*length);distance=np.linalg.norm(yz-a-t[:,None]*delta,axis=1);mask=(t>.000001)&(t<.999999)&(distance<.00015)&(abs(yz[:,1]-CUT)>.0001)
  ia=indices[(round(float(a[0]),7),round(float(a[1]),7))];ib=indices[(round(float(b[0]),7),round(float(b[1]),7))];values=(1-t)*xx[ia]+t*xx[ib];mask&=abs(values-xx)<.05;xx[mask]=values[mask]
ri=[];ci=[];vv=[];row=0
for length,a,b in edges:
 delta=b-a;t=(yz-a)@delta/(length*length);distance=np.linalg.norm(yz-a-t[:,None]*delta,axis=1);mask=(t>.000001)&(t<.999999)&(distance<.00015)
 ia=indices[(round(float(a[0]),7),round(float(a[1]),7))];ib=indices[(round(float(b[0]),7),round(float(b[1]),7))]
 for k in np.flatnonzero(mask):
  ri.extend([row]*3);ci.extend([int(k),ia,ib]);vv.extend([1000.,-1000.*(1-t[k]),-1000.*t[k]]);row+=1
weights=np.ones(len(xx));fixed=(abs(yz[:,1]-CUT)<.0001)|(xx<.00001);weights[fixed]=1e6
contact=coo_matrix((vv,(ri,ci)),shape=(row,len(xx))).tocsr();matrix=vstack([contact,diags(weights)]).tocsr();fit=lsqr(matrix,np.r_[np.zeros(row),xx*weights],atol=1e-11,btol=1e-11,iter_lim=3000);xx=np.maximum(0,fit[0])
for p in parts:
 v=p['v']
 for k,(x,y,z) in enumerate(v):
  value=join_width(y) if abs(z-CUT)<.0001 else xx[indices[(round(float(y),7),round(float(z),7))]];v[k,0]=np.sign(x)*round(float(value)*8192)/8192
 if p.get('native_triangle'):v[4]=(v[0]+v[6])/2;v[5]=(v[1]+v[7])/2

# Main deck, sharing the hull's original sheer and independent wood color.
outline={}
for p in parts:
 for x,y,z in p['v']:
  if x>=0 and z>=CUT-.0001 and z<=S.DECK_ENDS[1]+.0001 and abs(y-(S.deck(z)-.1))<.002:
   key=round(float(z),5)
   if key not in outline or x>outline[key][2]:outline[key]=(z,y+.1,x,max(0,x-.4))
deckrows=sorted(outline.values(),key=lambda a:a[0])
changed=True
while changed:
 changed=False
 for k in range(1,len(deckrows)-1):
  if min(abs(deckrows[k][0]-102.5),abs(deckrows[k][0]-107.))<.0002:continue
  a,m,b=deckrows[k-1:k+2];t=(m[0]-a[0])/max(b[0]-a[0],1e-12);error=max(abs(m[j]-((1-t)*a[j]+t*b[j])) for j in [1,2])
  if error<.0008:deckrows.pop(k);changed=True;break
def deckcell(a,b,kind,side=1):
 za,ya,wa,ia=a;zb,yb,wb,ib=b
 if kind=='wood':oa,ob,ina,inb=ia,ib,-ia,-ib
 elif kind=='cap':oa,ob,ina,inb=wa,wb,-wa,-wb
 else:oa,ob,ina,inb=wa,wb,ia,ib
 v=np.array([[ob,yb,zb],[inb,yb,zb],[ob,yb-.1,zb],[inb,yb-.1,zb],[oa,ya,za],[ina,ya,za],[oa,ya-.1,za],[ina,ya-.1,za]])
 if side==-1:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
 return v
for a,b in zip(deckrows,deckrows[1:]):
 if max(a[3],b[3])<1e-6:add(deckcell(a,b,'cap'),'Plain blue bow cap','Deck perimeter',HULL,zone='deck')
 else:
  add(deckcell(a,b,'wood'),'One physical layer of independently colored deck','Single main deck',WOOD,zone='deck',deckType='Wooden')
  for side in [1,-1]:add(deckcell(a,b,'edge',side),'Flush hull-blue deck edge','Deck perimeter',HULL,side=side,zone='deck')
selected=[p for p in parts if p['group']=='Single main deck' and p['v'][:,2].min()>=102.5-.0002 and p['v'][:,2].max()<=107.+.0002]
if len(selected)>1:
 width=min(abs(p['v'][:,0]).min() for p in selected);ids={id(p) for p in selected};parts=[p for p in parts if id(p) not in ids];a=(102.5,S.deck(102.5),width,width);b=(107.,S.deck(107.),width,width);add(deckcell(a,b,'wood'),'One-piece central anchor deck','Single main deck',WOOD,zone='deck',deckType='Wooden',anchor_center=True)
 for p in selected:
  v=p['v'];a=(v[4,2],v[4,1],v[4,0],width);b=(v[0,2],v[0,1],v[0,0],width)
  for side in [1,-1]:add(deckcell(a,b,'edge',side),'Anchor deck shoulder','Single main deck',WOOD,zone='deck',deckType='Wooden',side=side)

for e in list(ship.findall('part')):
 if int(e.get('instanceId')) not in keep:ship.remove(e)
for i in set(edited)&keep:
 e=current[i];p=oldmeta[i];v=p['v'];c=float(e.find('position').get('x'));scale=float(e.find('scale').get('x'));d=e.find('vertexData')
 for j,pre in enumerate(N.PRE):d.set(pre+'x',format(float(np.float32((round(float(v[j,0])*8192)/8192-c)/scale)),'.9g'))
nextid=max(current)+1;bygroup=collections.defaultdict(list)
for p in parts:
 v=p['v'];c=np.round(v.mean(0)*32)/32;local=(v-c).astype(np.float32);fmt=lambda x:format(float(np.float32(x)),'.9g');e=E.Element('part',id='701',instanceId=str(nextid));E.SubElement(e,'vertexData',**{pre+ax:fmt(local[j,k]) for j,pre in enumerate(N.PRE) for k,ax in enumerate('xyz')},sym='None');E.SubElement(e,'position',**{a:fmt(c[k]) for k,a in enumerate('xyz')});E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=p['color'],gloss='0',**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}));E.SubElement(e,'armor',value='32');ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=nextid,v=N.read701(e).tolist());bygroup[p['group']].append(nextid);nextid+=1
pg=ship.find('partGroups')
for g in list(pg):
 ids=[int(i) for i in g.get('ids','').split(',') if i and int(i) in keep];ids+=bygroup.pop(g.get('name'),[])
 if not ids:pg.remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) not in ids:g.set('primary',str(ids[0]))
assert not bygroup
ship.set('description','Petropavlovsk V7 | original approved stern retained | layered OBJ bow | simple deck and fair contacts');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(parts,ensure_ascii=False),'utf8')
out=dict(parts=len(ship.findall('part')),new_parts=len(parts),protected_parts=len(keep),retained_stern_parts=len(left),retained_stern_ids=[p['instanceId'] for p in left],softened_chine_ids=sorted(set(edited)&keep),maximum_chine_displacement_m=float(max(abs(displacements))),protected_ids=sorted(keep),removed_ids=sorted(set(current)-keep),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),new_hull_parts=sum(p['zone']!='deck' for p in parts),deck_parts=sum(p['zone']=='deck' for p in parts),max_warp=max(p.get('surface_warp',0) for p in parts),game_runtime_test=False)
(D/'build_report.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if not k.endswith('_ids')},indent=2));assert out['parts']<=3000
