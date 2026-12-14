from pathlib import Path
import sys,json,copy,math,collections,hashlib,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,LineString
from functools import lru_cache
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(S));sys.path.insert(0,str(D.parent/'tools'))
import native_io as N
# Load only the read-only source and geometry definitions, never the V1 writer.
scope={'__file__':str(S/'build.py'),'__name__':'petro_geometry'}
exec(compile((S/'build.py').read_text('utf8').split('# Fixed horizontal levels')[0],str(S/'build.py'),'exec'),scope)
original_row=scope['hullrow'];stem=scope['stem_limits'];BANDS=scope['BANDS'];PALETTE=scope['PALETTE'];HULL=scope['HULL'];UNDER=scope['UNDER']
def source_row(z,levels):
 r=original_row(z,levels)
 if z<=108:return r
 # Rebuild the marked upper-bow wedge as a rounded transverse entry. The
 # former two straight height spans made a large triangular planar cheek.
 # Blend into the existing hull aft of the cheek; retain the sharp stem,
 # exact deck edge, waterline-band heights and the separate anchor pockets.
 L=len(levels);deck=r[-2];top=deck-.10;bot=min(float(scope['BOW_BOT'](z)),top-.0001);low=max(bot,1.4);wl=max(0,float(scope['BOW_LOW'](z))) if bot<1.4 else 0.;wt=r[-1];t=float(np.clip((z-108)/2,0,1));blend=t*t*(3-2*t)
 for j,y in enumerate(r[:L]):
  if y<low-.000001:continue
  u=float(np.clip((y-low)/max(top-low,.00001),0,1));rounded=wl+(wt-wl)*math.sin(u*math.pi/2);r[L+j]=r[L+j]*(1-blend)+rounded*blend
 return r
METAL='838383';WOOD='675B4A';RIM=.40;DEPTH=.30
OLD=json.loads((S/'build_report.json').read_text('utf8'));META={p['instanceId']:p for p in json.loads((S/'parts.json').read_text('utf8'))}
root=E.parse(D/'input.na').getroot();ship=root.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')}
remove={i for i,p in META.items() if p['label'].startswith('Hull station') or p['group']=='Single main deck'}&original.keys()
remove|={i for i,p in META.items() if p['group']=='Propulsion shafts and supports' and p['id']==701}&original.keys()
protected={i:e for i,e in original.items() if i not in remove};protected_count=len(protected)

@lru_cache(None)
def row(z,levels):return source_row(float(z),np.array(levels))
@lru_cache(None)
def stem_cached(y):return stem(float(y))
def fix_stem(v):
 v=np.array(v,float)
 for q in v:
  if abs(q[0])<.000005:q[2]=np.clip(q[2],*stem_cached(round(float(q[1]),7)))
 return v
def cell_vertices(z0,z1,b0,t0,b1,t1,w00,w01,w10,w11):
 return fix_stem([[w11,t1,z1],[-w11,t1,z1],[w10,b1,z1],[-w10,b1,z1],[w01,t0,z0],[-w01,t0,z0],[w00,b0,z0],[-w00,b0,z0]])
def put(out,v,label,group,color,physics=True,**meta):
 v=np.round(v,5)
 if abs(N.volume(v))<1e-8:return
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 out.append(dict(v=v,label=label,group=group,color=color,physics=physics,armor=32 if physics else 8,**meta))

# Rebuild fairings and foil-section struts from the source, while preserving
# the twelve already-correct native round shafts/bearing parts in the save.
PP=[];BY=scope['BY'];VV=scope['V'];FF=scope['F']
def source(cid):return VV[FF[BY[cid]['ix']]]
def plane_segments(T,z):
 zz=float(np.clip(z,T[:,:,2].min()+.00001,T[:,:,2].max()-.00001));out=[]
 for t in T[(T[:,:,2].min(1)<=zz)&(T[:,:,2].max(1)>=zz)]:
  pp=[]
  for a,b in zip(t,np.roll(t,-1,axis=0)):
   if abs(b[2]-a[2])<1e-10:continue
   u=(zz-a[2])/(b[2]-a[2])
   if 0<=u<=1:pp.append((a+(b-a)*u)[:2])
  if len(pp)>=2:out.append(pp[:2])
 return np.array(out)
T=source(93775);axisref=next(s for s in OLD['shaft_reference'] if s['source_component']==97874);aa=np.array(axisref['rings'][0]['center']);bb=np.array(axisref['rings'][-1]['center']);uu=(bb-aa)/np.linalg.norm(bb-aa)
ZC=np.array([T[:,:,2].min(),-87.1277,-86.9415,-86.7276,-86.1,-84.56,-81.72,-76,T[:,:,2].max()]);sections=[]
for z in ZC:
 seg=plane_segments(T,z);bot,top=seg[:,:,1].min(),seg[:,:,1].max();axisy=aa[1]+uu[1]*(z-aa[2])/uu[2];mid=np.clip(axisy,bot+.00001,top-.00001);ys=np.r_[bot,bot+(mid-bot)*.2929,mid,mid+(top-mid)*.2929,mid+(top-mid)*.7071,top];r=[]
 for y in ys:
  vals=[]
  for a,b in seg:
   if abs(b[1]-a[1])<1e-10:
    if abs(y-a[1])<.00001:vals.extend([a[0],b[0]])
    continue
   u=(y-a[1])/(b[1]-a[1])
   if -.00001<=u<=1.00001:vals.append(a[0]+u*(b[0]-a[0]))
  if not vals:vals=[seg.reshape(-1,2)[np.argmin(abs(seg.reshape(-1,2)[:,1]-y)),0]]
  r.append([min(vals),max(vals),y,z])
 sections.append(r)
sections=np.array(sections)
for k in range(len(ZC)-1):
 for j in range(5):
  b0,t0=sections[k,j:j+2];b1,t1=sections[k+1,j:j+2];v=np.array([[t1[1],t1[2],ZC[k+1]],[t1[0],t1[2],ZC[k+1]],[b1[1],b1[2],ZC[k+1]],[b1[0],b1[2],ZC[k+1]],[t0[1],t0[2],ZC[k]],[t0[0],t0[2],ZC[k]],[b0[1],b0[2],ZC[k]],[b0[0],b0[2],ZC[k]]])
  for side in [1,-1]:put(PP,v*[side,1,1],'Refined source shaft entry fairing','Propulsion shafts and supports',UNDER,shaft_fairing=True,shaft_side=side,case_station=k,case_level=j)

from scipy.spatial import ConvexHull,cKDTree
for cid,left in [(96322,96459),(93108,93138)]:
 raw=source(cid);vertices=np.unique(np.round(raw.reshape(-1,3),5),axis=0);center=vertices.mean(0);_,_,axes=np.linalg.svd(vertices-center,full_matrices=False);q=(vertices-center)@axes.T;tt=(raw-center)@axes.T
 footprint=Polygon(q[ConvexHull(q[:,:2]).vertices,:2]);lo,hi=q[:,0].min(),q[:,0].max();ugrid=lo+(hi-lo)*np.array([0,.15,.5,.85,1]);profile=[]
 inv=[];tri=[]
 for t in tt:
  mat=np.c_[t[:,:2],np.ones(3)]
  if abs(np.linalg.det(mat))>1e-11:tri.append(t);inv.append(np.linalg.inv(mat))
 tri=np.array(tri);inv=np.array(inv);near=cKDTree(q[:,:2]);boundslo=tri[:,:,:2].min(1);boundshi=tri[:,:,:2].max(1)
 for u in ugrid:
  us=float(np.clip(u,lo+.00001,hi-.00001));line=footprint.intersection(LineString([(us,-20),(us,20)]));va,vb=line.bounds[1],line.bounds[3];vs=va+(vb-va)*np.array([0,.18,.5,.82,1]);r=[]
  for v in vs:
   pt=np.array([us,v]);ix=np.where(((boundslo<=pt+.00001)&(boundshi>=pt-.00001)).all(1))[0];bary=np.einsum('i,nij->nj',np.r_[pt,1],inv[ix]);ok=bary.min(1)>-.00003;hits=np.einsum('ni,ni->n',bary[ok],tri[ix[ok],:,2])
   if len(hits):w0,w1=float(hits.min()),float(hits.max())
   else:
    dist,ids=near.query(pt,k=4);w0,w1=float(q[ids,2].min()),float(q[ids,2].max())
   r.append([[us,v,w0],[us,v,w1]])
  profile.append(r)
 profile=np.array(profile)
 for i in range(4):
  for j in range(4):
   a,b,c,d=profile[i,j],profile[i,j+1],profile[i+1,j],profile[i+1,j+1];v=np.array([c[1],d[1],c[0],d[0],a[1],b[1],a[0],b[0]])@axes+center
   for side,refid in [(1,cid),(-1,left)]:put(PP,v*[side,1,1],'Source-sampled foil shaft strut','Propulsion shafts and supports',UNDER,source_component=refid,shaft_side=side,support_station=i,support_chord=j)
# Preserve the source bevels rather than approximating each strut as a broad
# envelope. Pair adjacent source triangles into eight-corner solid plates;
# unpaired triangles are covered by three genuine four-corner patches.
# The actual round shafts/bearing cases remain the existing twelve type-0s.
PP=[];source_pairing=[]
def plate(q,outward,cid,side,kind):
 q=np.array(q)*[side,1,1];outward=np.array(outward)*[side,1,1];n=np.cross(q[1]-q[0],q[2]-q[0])+np.cross(q[2]-q[0],q[3]-q[0]);n/=np.linalg.norm(n)
 # Native top winding is opposite q's winding. Reverse around the same
 # source diagonal when needed, then close the plate inward by 15 mm.
 if np.dot(-n,outward)<0:q=q[[2,1,0,3]];n=-n
 back=q+n*.015;v=np.array([q[0],q[1],back[0],back[1],q[3],q[2],back[3],back[2]])
 assert N.volume(v)>1e-10
 put(PP,v,'Source-shaped shaft '+kind,'Propulsion shafts and supports',UNDER,source_component=cid,shaft_side=side,source_surface_plate=True)
for cid,left,kind in [(93775,94317,'fairing'),(96322,96459,'foil strut'),(93108,93138,'foil strut')]:
 T=source(cid);center=T.reshape(-1,3).mean(0);relative=T-center;sourcevolume=float(np.einsum('ij,ij->i',relative[:,0],np.cross(relative[:,1],relative[:,2])).sum()/6);orientation=1 if sourcevolume>0 else -1;normal=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);norm=np.linalg.norm(normal,axis=1);good=norm>1e-8;T=T[good];normal=normal[good]/norm[good,None];edges=collections.defaultdict(list)
 for i,t in enumerate(T):
  for a,b in zip(t,np.roll(t,-1,axis=0)):edges[tuple(sorted((tuple(np.round(a,5)),tuple(np.round(b,5)))))].append(i)
 candidates=[]
 for key,ids in edges.items():
  if len(ids)!=2:continue
  i,j=ids;cos=float(normal[i]@normal[j])
  if cos<.2:continue
  a,c=map(np.array,key);b=next(v for v in T[i] if min(np.linalg.norm(v-a),np.linalg.norm(v-c))>.00002);d=next(v for v in T[j] if min(np.linalg.norm(v-a),np.linalg.norm(v-c))>.00002);q=np.array([a,b,c,d]);n=normal[i]+normal[j];ax=int(np.argmax(abs(n)));uv=np.delete(q,ax,axis=1);p=Polygon(uv)
  if not p.is_valid or p.area<1e-8 or p.convex_hull.area-p.area>1e-5:continue
  candidates.append((cos,float(np.linalg.norm(a-c)),i,j,q))
 candidates.sort(key=lambda q:(q[0],q[1]),reverse=True);used=set();quads=[]
 for cos,length,i,j,q in candidates:
  if i in used or j in used:continue
  used|={i,j};quads.append((q,normal[i]*orientation))
 for i,t in enumerate(T):
  if i in used:continue
  center=t.mean(0)
  for j in range(3):quads.append((np.array([t[j],(t[j]+t[(j+1)%3])/2,center,(t[j]+t[(j-1)%3])/2]),normal[i]*orientation))
 for q,outward in quads:
  plate(q,outward,cid,1,kind);plate(q,outward,left,-1,kind)
 source_pairing.append(dict(source_positive_component=cid,source_negative_component=left,source_triangles_each=len(T),paired_quads_each=len(used)//2,remaining_triangles_each=len(T)-len(used),native_parts_each=len(quads),surface_thickness_m=.015,closure_direction='inward',source_signed_volume_m3=sourcevolume))
fixed_count=protected_count+len(PP)
print('Refined propulsion:',len(PP),'new 701 + 12 retained native 0',flush=True)
def hull(Z,Y):
 YY=tuple(Y);R=np.array([row(float(z),YY) for z in Z]);L=len(Y);out=[]
 for k,(za,zb) in enumerate(zip(Z,Z[1:])):
  for j in range(L-1):
   b0,t0=R[k,j:j+2];b1,t1=R[k+1,j:j+2]
   if max(t0-b0,t1-b1)<.00001:continue
   mid=(Y[j]+Y[j+1])/2
   if mid<BANDS[0]:color,group=UNDER,'Hull below waterline'
   elif mid>BANDS[-1]:color,group=HULL,'Hull above waterline'
   else:color,group=PALETTE[int(np.clip(np.searchsorted(BANDS,mid)-1,0,4))],'Waterline 5 layers'
   v=cell_vertices(za,zb,b0,t0,b1,t1,*R[k,L+j:L+j+2],*R[k+1,L+j:L+j+2])
   put(out,v,f'Hull station {k:03} level {j:02}',group,color,station=k,level=j)
 return out,R

def deck(Z,R,hullparts):
 # An inset polygon gives a true constant-width perimeter rather than merely
 # shrinking the beam, including both anchor pockets and the rounded stern.
 W=R[:,-1];H=R[:,-2];outline=Polygon([(float(w),float(z)) for w,z in zip(W,Z)]+[(-float(w),float(z)) for w,z in zip(W[::-1],Z[::-1])]).buffer(0)
 if outline.geom_type!='Polygon':outline=max(outline.geoms,key=lambda p:p.area)
 inset=outline.buffer(-RIM,join_style=2)
 assert inset.geom_type=='Polygon' and not inset.is_empty
 extra=np.array(inset.exterior.coords)[:,1];grid=np.unique(np.round(np.r_[Z,extra],5));grid=grid[(grid>=Z[0])&(grid<=Z[-1])]
 out=[];T=np.concatenate([p['v'][N.F] for p in hullparts]);selected=[]
 for t in T:
  if t[:,0].min()<-.00001:continue
  mat=np.c_[t[:,1:],np.ones(3)]
  if abs(np.linalg.det(mat))>1e-10:selected.append((t,np.linalg.inv(mat)))
 ts=np.array([a for a,b in selected]);inv=np.array([b for a,b in selected]);lo=ts[:,:,1:].min(1);hi=ts[:,:,1:].max(1)
 def skin(y,z,fallback):
  pt=np.array([y,z]);ix=np.where(((lo<=pt+.00003)&(hi>=pt-.00003)).all(1))[0]
  if not len(ix):return fallback
  b=np.einsum('i,nij->nj',np.r_[pt,1],inv[ix]);ok=b.min(1)>=-.00004
  return float(np.max(np.einsum('ni,ni->n',b[ok],ts[ix[ok],:,0]))) if ok.any() else fallback
 def widths(z):
  line=inset.intersection(LineString([(-30,z),(30,z)]));inner=0 if line.is_empty else max(0,line.bounds[2]);return float(np.interp(z,Z,W)),inner,float(np.interp(z,Z,H))
 records=[]
 for k,(za,zb) in enumerate(zip(grid,grid[1:])):
  if zb-za<.00005:continue
  oa,ia,ya=widths(za);ob,ib,yb=widths(zb)
  if max(ia,ib)<.00001:
   # One complete symmetric metal cap closes the narrow tip; never overlap
   # two mirrored strips at the centreline.
   ba=min(oa,skin(ya-DEPTH,za,oa));bb=min(ob,skin(yb-DEPTH,zb,ob))
   put(out,cell_vertices(za,zb,ya-DEPTH,ya,yb-DEPTH,yb,ba,oa,bb,ob),'Perimeter solid end cap','Deck perimeter',METAL,deck_segment=k,cap=True)
   continue
  ba=min(ia,max(0,skin(ya-.10,za,oa)));bb=min(ib,max(0,skin(yb-.10,zb,ob)))
  put(out,cell_vertices(za,zb,ya-.10,ya,yb-.10,yb,ba,ia,bb,ib),'Single wooden main deck','Single main deck',WOOD,deck_segment=k,deckType='Wooden')
  # Each outer side is a physically separate border; its lower lip follows
  # the actual new hull triangles and remains buried inside the shell.
  for side in [1,-1]:
   xa=min(oa,max(0,skin(ya-DEPTH,za,oa)));xb=min(ob,max(0,skin(yb-DEPTH,zb,ob)));la=min(ia,max(0,xa-.0001));lb=min(ib,max(0,xb-.0001))
   v=np.array([[ob,yb,zb],[ib,yb,zb],[xb,yb-DEPTH,zb],[lb,yb-DEPTH,zb],[oa,ya,za],[ia,ya,za],[xa,ya-DEPTH,za],[la,ya-DEPTH,za]])*[side,1,1]
   put(out,v,'Flush metal perimeter','Deck perimeter',METAL,deck_segment=k,side=side)
   records.append(dict(segment=k,side=side,outer_front=[side*ob,yb,zb],outer_back=[side*oa,ya,za],inner_front=[side*ib,yb,zb],inner_back=[side*ia,ya,za]))
 return out,dict(outline=list(outline.exterior.coords),inset=list(inset.exterior.coords),width=RIM,buried_depth=DEPTH,stations=grid.tolist(),records=records)

Z=np.array(OLD['stations']);Y=np.array(OLD['horizontal_levels']);changes=[]
def generate(z,y):
 hp,r=hull(z,y);dp,proof=deck(z,r,hp);return hp,dp,proof
HP,DP,DECK=generate(Z,Y)
print('Baseline with proper deck:',fixed_count+len(HP)+len(DP),'protected',protected_count,'hull',len(HP),'deck',len(DP),flush=True)

# Refine source curvature in two directions. New sections are shared by all
# heights, so no independently fitted T junctions or surface cracks are added.
for iteration in range(60):
 count=fixed_count+len(HP)+len(DP);remaining=3000-count
 if remaining<8:break
 proposals=[]
 # Horizontal section refinement measures normal distance, not raw X error
 # near the nearly horizontal bottom, where X alone exaggerates the error.
 for a,b in zip(Y,Y[1:]):
  if b-a<.12:continue
  y=(a+b)/2
  if BANDS[0]-.001<y<BANDS[-1]+.001:continue
  errors=[]
  for z in Z[1:-1:2]:
   q=row(float(z),tuple([a,y,b]));h=q[:3];x=q[3:6]
   if abs(h[2]-h[0])<.00001 or max(x)<.01:continue
   delta=np.array([x[2]-x[0],h[2]-h[0]]);pt=np.array([x[1]-x[0],h[1]-h[0]]);err=abs(delta[0]*pt[1]-delta[1]*pt[0])/max(np.linalg.norm(delta),1e-8);errors.append(err*(3 if z>108 and y>1.4 else 1))
  if errors:proposals.append((max(errors)/.025,'y',y))
 for a,b in zip(Z,Z[1:]):
  if b-a<.22:continue
  z=(a+b)/2;q=row(float(z),tuple(Y));qa=row(float(a),tuple(Y));qb=row(float(b),tuple(Y));pred=(qa+qb)/2;L=len(Y)
  # Account for both side curvature and the sheer/deck edge. Ends get more
  # attention; the flat underwater midsection remains economical.
  error=float(max(np.max(abs(q[L:2*L]-pred[L:2*L])),abs(q[-2]-pred[-2]),abs(q[-1]-pred[-1])))
  weight=1.7 if z>80 or z<-80 else 1
  proposals.append((error*weight/.04,'z',z))
 proposals.sort(reverse=True);accepted=False
 for score,axis,value in proposals[:20]:
  nz=np.sort(np.r_[Z,value]) if axis=='z' else Z;ny=np.sort(np.r_[Y,value]) if axis=='y' else Y
  hp,dp,proof=generate(nz,ny);n=fixed_count+len(hp)+len(dp)
  if n>3000:continue
  if n<=count:continue
  Z,Y,HP,DP,DECK=nz,ny,hp,dp,proof;changes.append(dict(axis=axis,value=float(value),parts_added=n-count,score=score));accepted=True;print('Refinement',iteration,axis,round(value,4),'total',n,flush=True);break
 if not accepted:break

# Finish the exact authorized budget by dividing the longest exposed deck
# panels into practical editable lengths. This is an exact union of existing
# solids, not an extra layer, tiny hidden block or a change of hull contour.
extra=3000-(fixed_count+len(HP)+len(DP));panel_splits=[]
while extra>0:
 candidates=[(np.ptp(p['v'][:,2]),i) for i,p in enumerate(DP) if p['group']=='Single main deck'];length,i=max(candidates);p=DP.pop(i);v=p['v'];front=v[:4];back=v[4:];mid=(front+back)/2
 a=copy.deepcopy(p);b=copy.deepcopy(p);a['v']=np.vstack((front,mid));b['v']=np.vstack((mid,back));a['label']=b['label']='Single wooden main deck panel';a['panel_split']=b['panel_split']=True;DP.extend([a,b]);panel_splits.append(dict(original_length_m=float(length),segment=p['deck_segment']));extra-=1
newparts=HP+DP+PP;assert len(newparts)+protected_count==3000

# Refit the buried perimeter against actual native triangle faces. Shared
# bottom nodes are solved together so adjacent trim pieces stay connected.
HT=np.concatenate([p['v'][N.F] for p in HP]);ST=[];SI=[]
for t in HT:
 if t[:,0].min()<-.00001:continue
 mat=np.c_[t[:,1:],np.ones(3)]
 if abs(np.linalg.det(mat))>1e-10:ST.append(t);SI.append(np.linalg.inv(mat))
ST=np.array(ST);SI=np.array(SI);SLO=ST[:,:,1:].min(1);SHI=ST[:,:,1:].max(1)
def native_skin(y,z):
 pt=np.array([y,z]);ix=np.where(((SLO<=pt+.00003)&(SHI>=pt-.00003)).all(1))[0]
 if not len(ix):return None
 b=np.einsum('i,nij->nj',np.r_[pt,1],SI[ix]);ok=b.min(1)>-.00004
 return float(np.max(np.einsum('ni,ni->n',b[ok],ST[ix[ok],:,0]))) if ok.any() else None
trim_refits=[]
for iteration in range(8):
 limits={};worst=0.
 for p in DP:
  if p['group']!='Deck perimeter':continue
  v=p['v'];low=v[[2,3,6,7]];a=low[:2][np.argmax(abs(low[:2,0]))];b=low[2:][np.argmax(abs(low[2:,0]))];over=0.
  for u in np.linspace(0,1,41):
   q=a+(b-a)*u;x=native_skin(q[1],q[2])
   if x is not None:over=max(over,abs(q[0])-x)
  if over<=.00002:continue
  worst=max(worst,over)
  for q in [a,b]:
   key=(round(float(q[1]),5),round(float(q[2]),5));limits[key]=min(limits.get(key,float('inf')),max(0,abs(q[0])-over-.0001))
 if not limits:break
 for p in DP:
  if p['group']!='Deck perimeter':continue
  v=p['v']
  for pair in [[2,3],[6,7]]:
   q=v[pair[np.argmax(abs(v[pair,0]))]];key=(round(float(q[1]),5),round(float(q[2]),5));limit=limits.get(key)
   if limit is None:continue
   for i in pair:
    sign=-1 if v[i,0]<0 else 1;v[i,0]=sign*min(abs(v[i,0]),limit)
  assert N.volume(v)>1e-10,('trim refit volume',p['deck_segment'])
 trim_refits.append(dict(iteration=iteration,maximum_before_m=worst,shared_lower_nodes=len(limits)))

# Quantize nearby part pivots on a binary grid, then solve repeated world
# coordinates together for exact float32 reconstruction at all new seams.
centers=[];origins=collections.defaultdict(set)
for p in newparts:
 v=np.round(p['v'],5);c=np.round(v.mean(0)*32)/32;centers.append(c)
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1;origins[(ax,round(float(q[ax]*sign),5))].add(float(c[ax]*sign))
solved={};maximum=0.
for key,oo in origins.items():
 value=key[1];cc=np.array(sorted(oo));answer=None
 # Quantize to the coarsest float32 spacing needed by any participating
 # pivot/local value, then serialize round-trip float32 numbers. This keeps
 # tiny inset-offset nodes distinct near the centre rather than snapping
 # them several millimetres merely to force five decimal characters.
 extent=max(float(np.max(abs(cc))),float(np.max(abs(value-cc))),abs(value),.03125);step=2.**(math.frexp(extent)[1]-24);answer=round(value/step)*step;native=(answer-cc).astype(np.float32)+cc.astype(np.float32)
 if not np.all(native.view(np.uint32)==native.view(np.uint32)[0]):answer=None
 assert answer is not None,key
 solved[key]=answer;maximum=max(maximum,abs(answer-value))
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in remove:ship.remove(e)
nextid=max(original)+1;bygroup=collections.defaultdict(list)
for p,c in zip(newparts,centers):
 v=np.round(p['v'],5)
 for q in v:
  for ax in range(3):
   sign=(-1 if q[ax]<0 else 1) if ax==0 else 1;q[ax]=sign*solved[(ax,round(float(q[ax]*sign),5))]
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 fmt=lambda x:format(float(np.float32(x)),'.9g')
 local=(v-c).astype(np.float32);e=E.Element('part',id='701',instanceId=str(nextid));E.SubElement(e,'vertexData',**{pre+ax:fmt(local[j,t]) for j,pre in enumerate(N.PRE) for t,ax in enumerate('xyz')},sym='None');E.SubElement(e,'position',**{ax:fmt(c[j]) for j,ax in enumerate('xyz')});E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=p['color'],gloss='0',**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}));E.SubElement(e,'armor',value='32')
 ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=nextid,v=N.read701(e).tolist());bygroup[p['group']].append(nextid);nextid+=1
pg=ship.find('partGroups')
for g in list(pg):
 ids=[int(x) for x in g.get('ids','').split(',') if x and int(x) not in remove];ids+=bygroup.pop(g.get('name'),[]);ids=list(dict.fromkeys(ids))
 if not ids:pg.remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) not in ids:g.set('primary',str(ids[0]))
for name,ids in bygroup.items():
 hotkey=next(str(i) for i in range(10) if str(i) not in {g.get('hotkey') for g in pg});E.SubElement(pg,'group',name=name,hotkey=hotkey,primary=str(ids[0]),ids=','.join(map(str,ids)))
assert len(pg)<=10
ship.set('description','Petropavlovsk V2 | 3000 parts | refined full-beam 701 hull | flush metal perimeter / single native wooden deck | current user edits preserved | source-sampled shaft fairings and foil struts');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
for p in newparts:
 if isinstance(p['v'],np.ndarray):p['v']=p['v'].tolist()
(D/'parts.json').write_text(json.dumps(newparts,ensure_ascii=False),'utf8')
report=dict(parts=3000,input_parts=len(original),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),protected_parts=protected_count,protected_ids=sorted(protected),removed_ids=sorted(remove),hull_parts=len(HP),wooden_deck_parts=sum(p['group']=='Single main deck' for p in DP),metal_perimeter_parts=sum(p['group']=='Deck perimeter' for p in DP),deck_width_m=RIM,deck_border_depth_m=DEPTH,wood_color=WOOD,metal_color=METAL,stations=Z.tolist(),horizontal_levels=Y.tolist(),changes=changes,deck_panel_splits=panel_splits,maximum_coordinate_adjustment_m=maximum,propulsion_parts=12+len(PP),propulsion_limit_released_by_user=True,round_shafts_and_bearings_unchanged=True,user_added_mod_turrets_preserved=3,shifted_superstructure_preserved=True,game_runtime_test=False,source_geometry_sha256=OLD['source_sha256'])
report['trim_lower_lip_refits']=trim_refits
report['propulsion_source_surface_rebuild']=source_pairing
report['bow_red_region_rebuilt']='Upper bow Z>108m rebuilt with rounded transverse entry, smoothly blended by Z=110m; previous large triangular planar cheek removed; sharp stem and deck perimeter retained.'
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');(D/'deck_reference.json').write_text(json.dumps(DECK,ensure_ascii=False),'utf8')
print(json.dumps({k:v for k,v in report.items() if k in ['parts','input_parts','protected_parts','hull_parts','wooden_deck_parts','metal_perimeter_parts','propulsion_parts','maximum_coordinate_adjustment_m']},indent=2))
