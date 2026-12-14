from pathlib import Path
import sys,json,pickle,math,copy,collections
from functools import lru_cache
import numpy as np
from shapely.geometry import Polygon,box,LineString,Point
from shapely.ops import unary_union,triangulate
from shapely.strtree import STRtree
from scipy.interpolate import RectBivariateSpline
from scipy.interpolate import PchipInterpolator
from scipy.sparse import coo_matrix,vstack,eye
from scipy.optimize import lsq_linear
D=Path(__file__).parent;S=D.parent/'petro_20261114';sys.path.insert(0,str(D.parent/'tools'));sys.path.insert(0,str(D.parent/'petro_v3_fair_ends'))
import native_io as N
from topology import T,polys,simplify_ring,deck_profile
HULL='687C88';UNDER='70513A';WOOD='675B4A';BANDS=np.array([-.1,.2,.5,.8,1.1,1.4]);PAL=['765D43','7B6B50','7A7764','748079','6D7E84'];THICK=.10
zd,yd=deck_profile()
def deck(z):
 z=float(z);v=float(np.interp(z,zd,yd));k=45.066002;r=4.;s=(4.591505-4.074004)/(56.322002-k)
 if k-r<z<k+r:
  q=np.arange(k-r,k+r+.01,2.);v=float(np.interp(z,q,4.074004+s*(q-k+r)**2/(4*r)))
 if 102.5<=z<=107.:
  va,vb=np.interp([102.5,107.],zd,yd);v=float(va+(vb-va)*(z-102.5)/4.5)
 return v
ZDECK=np.unique(np.r_[zd,np.arange(41.066002,49.066003,2.),102.5,107.]);YDECK=np.array([deck(z) for z in ZDECK])
def below(offset):return Polygon([(-20,zd[0]-1),(-20,zd[-1]+1)]+[(y-offset,z) for y,z in zip(YDECK[::-1],ZDECK[::-1])])
CORE=below(THICK);TOP=below(-.30);ANCHOR_ZONE=box(-20,102.5,20,107.).difference(below(2.0));raw=pickle.load(open(D.parent/'petro_v3_fair_ends'/'envelope.pkl','rb'))
source_tree=STRtree([r['poly'] for r in raw]);PATCH_TOP=None;ANCHOR_TOP=None;ANCHOR_ROWS=None
pieces=[]
for r in raw:
 for zone,p in [('core',r['poly'].intersection(CORE).difference(ANCHOR_ZONE)),('bow_side',r['poly'].difference(CORE).intersection(TOP).intersection(box(-20,90,20,120)))]:
  if p.is_empty:continue
  for lo,hi,group,color in [(-20,-.1,'Hull below waterline',UNDER)]+[(a,b,'Waterline 5 layers',c) for a,b,c in zip(BANDS,BANDS[1:],PAL)]+[(1.4,20,'Hull above waterline',HULL)]:
   for q in polys(p.intersection(box(lo,-120,hi,125))):pieces.append(dict(poly=q,plane=r['plane'],source=r['source'],zone=zone,group=group,color=color))

# Mid-forebody keeps a sparse, mostly orthogonal edit grid. Source planes
# remain unchanged; only long patches are divided at meaningful intervals.
newpieces=[]
zcuts=np.r_[14.,np.arange(18.,72.,4.),72.]
for p in pieces:
 if p['zone']!='core' or p['group']!='Hull above waterline':newpieces.append(p);continue
 lo,za,hi,zb=p['poly'].bounds;zs=np.r_[za,zcuts[(zcuts>za+1e-7)&(zcuts<zb-1e-7)],zb]
 for a,b in zip(zs,zs[1:]):
  ys=[lo,hi] if (a+b)/2<14 or (a+b)/2>72 else sorted(set([lo,hi]+([2.8] if lo<2.8<hi else [])))
  for j,(yl,yh) in enumerate(zip(ys,ys[1:])):
   for poly in polys(p['poly'].intersection(box(yl,a,yh,b))):
    q=copy.copy(p);q['poly']=poly;q['tile']=(int(np.searchsorted(zcuts,(a+b)/2)),int(yl>=2.8)) if 14<(a+b)/2<72 else None;newpieces.append(q)
pieces=newpieces

# Coherent source facets: merge true planes, then pair triangles only when
# their shared edge has the same 3-D position. No fitted flare or moving stem.
plane_groups=collections.defaultdict(list)
for p in pieces:plane_groups[(p['zone'],p['group'],p['color'],tuple(np.round(p['plane'],5)),p.get('tile'))].append(p)
cells=[]
for key,pp in plane_groups.items():
 for poly in polys(unary_union([p['poly'] for p in pp])):
  ring=simplify_ring(np.array(poly.exterior.coords)[:-1],1e-7)
  if len(ring)<=4 and not poly.interiors and Polygon(ring).convex_hull.area-Polygon(ring).area<1e-8:
   qq=[ring]
  else:qq=[np.array(t.exterior.coords)[:3] for t in triangulate(poly) if poly.covers(t.representative_point()) and t.intersection(poly).area>=t.area-1e-8]
  for q in qq:cells.append(dict(q=q,planes=[pp[0]['plane']],sources=sorted(set(p['source'] for p in pp)),zone=key[0],group=key[1],color=key[2],tile=key[4]))
edges=collections.defaultdict(list)
for i,p in enumerate(cells):
 if len(p['q'])!=3:continue
 for a,b in zip(p['q'],np.roll(p['q'],-1,axis=0)):edges[(p['zone'],p['color'],p.get('tile'),tuple(sorted((tuple(np.round(a,7)),tuple(np.round(b,7))))))].append(i)
choices=[]
for key,ids in edges.items():
 if len(ids)!=2:continue
 i,j=ids;a,c=map(np.array,key[-1]);b=max(cells[i]['q'],key=lambda v:min(np.linalg.norm(v-a),np.linalg.norm(v-c)));d=max(cells[j]['q'],key=lambda v:min(np.linalg.norm(v-a),np.linalg.norm(v-c)));q=np.array([a,b,c,d]);p=Polygon(q)
 if not p.is_valid or p.area<1e-9 or p.convex_hull.area-p.area>1e-8:continue
 pa,pb=cells[i]['planes'][0],cells[j]['planes'][0]
 if max(abs(np.c_[[a,c],np.ones(2)]@(pa-pb)))>.00005:continue
 na=np.r_[1,-pa[:2]];nb=np.r_[1,-pb[:2]];cos=float(na@nb/np.linalg.norm(na)/np.linalg.norm(nb))
 if cos<.5:continue
 choices.append((cos,float(np.linalg.norm(a-c)),i,j,q))
used=set();quads=[]
for cos,ln,i,j,q in sorted(choices,key=lambda x:(x[0],x[1]),reverse=True):
 if i in used or j in used:continue
 p=copy.deepcopy(cells[i]);p['q']=q;p['planes']+=cells[j]['planes'];p['sources']+=cells[j]['sources'];quads.append(p);used|={i,j}
for i,p in enumerate(cells):
 if i in used:continue
 p=copy.deepcopy(p)
 if len(p['q'])==3:p['q']=np.vstack((p['q'],(p['q'][0]+p['q'][2])/2))
 quads.append(p)
def xat(p,q):
 vals=np.c_[q,np.ones(len(q))]@np.array(p['planes']).T
 return vals[:,0] if vals.shape[1]==1 else np.array([vals[0].mean(),vals[1,0],vals[2].mean(),vals[3,1]])
def native(q,inner=None):
 a=np.array(q);b=a.copy();b[:,0]=-a[:,0] if inner is None else inner
 v=np.array([a[0],b[0],a[1],b[1],a[3],b[3],a[2],b[2]])
 if N.volume(v)<0:v=v[[6,7,2,3,4,5,0,1]]
 return v
def add(out,v,label,group,color,**kw):
 if N.volume(v)<1e-7 or N.volume(np.round(v,5))<1e-7:return
 out.append(dict(v=v,label=label,group=group,color=color,physics=True,**kw))
HP=[];BW=[]
for k,p in enumerate(quads):
 poly=Polygon(p['q'])
 if poly.area/max(poly.length,1e-9)<.00005:continue
 q=np.c_[np.maximum(0,xat(p,p['q'])),p['q']];meta=dict(source_indices=sorted(set(p['sources'])),source_panel=k,zone=p['zone'],source_exact=True)
 if p['zone']=='core':add(HP,native(q),'Source-aligned full-beam hull',p['group'],p['color'],**meta)
 else:
  inner=np.maximum(q[:,0]-.08,0)
  if q[:,0].max()<.08:add(BW,native(q),'Restored original bow side end','Hull above waterline',HULL,full_beam_tip=True,**meta)
  else:
   for side in [1,-1]:
    v=native(q,inner)*[side,1,1]
    if side==-1:v=v[[6,7,2,3,4,5,0,1]]
    add(BW,v,'Restored original straight bow side','Hull above waterline',HULL,side=side,**meta)

def source_x(y,z):
 p=Point(y,z);hits=[]
 for idx in source_tree.query(p.buffer(.00003)):
  r=raw[idx]
  if r['poly'].distance(p)>.00003:continue
  hits.append(float(np.r_[y,z,1]@r['plane']))
 return max(0,max(hits,default=0))

def smooth_mid():
 global PATCH_TOP
 za,zb=14.,72.;inner_a,inner_b=17.,69.
 def upper_knuckle(z,yt):
  high=float(np.interp(z,zd,yd))+.22;yy=[1.4,1.767,yt,high]
  for idx in source_tree.query(LineString([(1.4,z),(high,z)])):
   q=raw[idx]['poly'].intersection(LineString([(1.4,z),(high,z)]))
   if q.geom_type=='LineString' and not q.is_empty:yy.extend(np.array(q.coords)[:,0])
  yy=sorted(set(np.round(yy,5)));keep=[]
  for y in yy:
   if not keep or y-keep[-1]>.001:keep.append(y)
  xx=np.array([source_x(y,z) for y in keep]);slopes=np.diff(xx)/np.diff(keep);runs=[];start=None
  for i,slope in enumerate(slopes):
   good=abs(slope)<.025 and keep[i]>=np.interp(z,zd,yd)-.45 and min(xx[i:i+2])>max(xx)*.85
   if good and start is None:start=i
   if start is not None and (not good or i==len(slopes)-1):
    end=i if not good else i+1
    if keep[end]-keep[start]>.04:runs.append((keep[end]-keep[start],keep[start]))
    start=None
  k=max(runs)[1] if runs else yt
  return float(np.clip(k,3.61,yt))
 # Fit the actual OBJ surface, rather than a guessed upper/lower flare.
 zs=np.linspace(za,zb,79);tt=np.linspace(0,1,29);values=np.array([[source_x(1.4+t*(deck(z)-THICK-1.4),z) for t in tt] for z in zs]);spline=RectBivariateSpline(zs,tt,values,kx=3,ky=3,s=.004**2*values.size)
 critical=[]
 for r in raw:
  q=r['poly'].intersection(LineString([(1.4,za),(1.4,zb)]))
  if q.geom_type=='LineString' and not q.is_empty:critical.extend(np.array(q.coords)[:,1])
 zz=np.unique(np.r_[inner_a,inner_b,np.arange(inner_a,inner_b,1.5),critical,ZDECK[(ZDECK>=inner_a)&(ZDECK<=inner_b)]]);zz=zz[(zz>=inner_a)&(zz<=inner_b)]
 merged=[]
 for z in zz:
  if merged and z-merged[-1]<.40:
   if np.min(abs(ZDECK-z))<1e-7 or (min(abs(np.array(critical)-z),default=10)<1e-7 and min(abs(np.array(ZDECK)-merged[-1]),default=10)>.00001):merged[-1]=z
  else:merged.append(z)
 zz=np.array(merged);rr=[]
 for z in zz:
  yt=deck(z)-THICK;ys=np.array([1.4,1.767,2.3,3.3,3.6,upper_knuckle(z,yt),yt]);xs=np.array([source_x(y,z) for y in ys])
  rr.append(np.c_[xs,ys,np.full(len(ys),z)])
 rr=np.array(rr);nx,ny=rr.shape[:2];original=rr[:,:,0].ravel();ri=[];ci=[];data=[];rowid=0
 for k in range(nx-1):
  for j in range(ny-1):
   ids=[k*ny+j,(k+1)*ny+j,(k+1)*ny+j+1,k*ny+j+1];q=rr.reshape(-1,3)[ids,1:];m=np.c_[q,np.ones(4)];co=np.array([(-1)**i*np.linalg.det(np.delete(m,i,axis=0)) for i in range(4)]);co/=max(np.linalg.norm(co),1e-10)
   for idx,v in zip(ids,co):ri.append(rowid);ci.append(idx);data.append(v*22)
   rowid+=1
 mat=vstack((coo_matrix((data,(ri,ci)),shape=(rowid,len(original))).tocsr(),eye(len(original),format='csr'))).tocsr();rhs=np.r_[np.zeros(rowid),original];radius=np.full_like(original,.008);fixed=np.zeros((nx,ny),bool);fixed[:,[0,-1]]=True;fixed[[0,-1],:]=True;fixed[:,-2]=True;radius[fixed.ravel()]=1e-9
 fit=lsq_linear(mat,rhs,bounds=(original-radius,original+radius),tol=1e-7,lsmr_tol=1e-7);rr[:,:,0]=fit.x.reshape(nx,ny)
 out=[]
 def fitted(q,label,**meta):
  q=np.array(q)
  if len(q)==3:q=np.vstack((q,(q[0]+q[2])/2))
  else:
   options=[q,np.roll(q,1,axis=0)];scores=[]
   for candidate in options:
    error=0.
    for ids in [[0,1,2],[0,2,3]]:
     tri=candidate[ids]
     for bary in [[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]:
      p=np.array(bary)@tri;error=max(error,abs(p[0]-source_x(p[1],p[2])))
    scores.append(error)
   q=options[int(np.argmin(scores))]
  add(out,native(q),label,'Hull above waterline',HULL,source_fitted=True,**meta)
 strips={}
 for j in range(ny-1):
  bad=[]
  for k,(a,b) in enumerate(zip(rr,rr[1:])):
   q=np.array([b[j+1],b[j],a[j],a[j+1]]);errs=[]
   for candidate in [q,np.roll(q,1,axis=0)]:
    error=0.
    for ids in [[0,1,2],[0,2,3]]:
     for bary in [[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]:
      p=np.array(bary)@candidate[ids];error=max(error,abs(p[0]-source_x(p[1],p[2])))
    errs.append(error)
   if min(errs)>.028:bad.append(k)
  if bad:strips[j]=(max(0,min(bad)-2),min(nx-2,max(bad)+2))
 for k,(a,b) in enumerate(zip(rr,rr[1:])):
  for j in range(ny-1):
   if j in strips and strips[j][0]<=k<=strips[j][1]:
    lo,hi=strips[j];ma=(a[j]+a[j+1])/2;mb=(b[j]+b[j+1])/2
    if k>lo:ma[0]=source_x(ma[1],ma[2])
    if k<hi:mb[0]=source_x(mb[1],mb[2])
    fitted([mb,b[j],a[j],ma],'Smooth source-fitted mid-forebody',zone='smooth_mid',station=k,level=j,local_height_refinement=True)
    fitted([b[j+1],mb,ma,a[j+1]],'Smooth source-fitted mid-forebody',zone='smooth_mid',station=k,level=j,local_height_refinement=True)
   else:
    q=np.array([b[j+1],b[j],a[j],a[j+1]]);fitted(q,'Smooth source-fitted mid-forebody',zone='smooth_mid',station=k,level=j)
 # A small number of convex transition solids match every original end-node.
 top_nodes=[rr[0,-1],rr[-1,-1]]
 for end,z0,z1,regular in [('aft',za,inner_a,rr[0]),('fore',inner_b,zb,rr[-1])]:
  original_z=z0 if end=='aft' else z1;ys=[1.4,deck(original_z)-THICK]
  for r in raw:
   q=r['poly'].intersection(LineString([(1.4,original_z),(deck(original_z)-THICK,original_z)]))
   if q.geom_type=='LineString' and not q.is_empty:ys.extend(np.array(q.coords)[:,0])
  ys=np.unique(np.round(ys,7));source_points=np.array([[source_x(y,original_z),y,original_z] for y in ys]);left=source_points if end=='aft' else regular;right=regular if end=='aft' else source_points
  i=j=0;tl=(left[:,1]-1.4)/(left[-1,1]-1.4);tr=(right[:,1]-1.4)/(right[-1,1]-1.4)
  while i<len(left)-1 or j<len(right)-1:
   if i==len(left)-1:q=[left[i],right[j],right[j+1]];j+=1
   elif j==len(right)-1:q=[left[i],right[j],left[i+1]];i+=1
   elif abs(tl[i+1]-tr[j+1])<.09 or (i==len(left)-2 and j==len(right)-2):q=[left[i],right[j],right[j+1],left[i+1]];i+=1;j+=1
   elif tl[i+1]<tr[j+1]:q=[left[i],right[j],left[i+1]];i+=1
   else:q=[left[i],right[j],right[j+1]];j+=1
   fitted(q,'Coherent mid-forebody transition',zone='smooth_mid_transition')
  top_nodes.extend([source_points[-1],regular[-1]])
 tops=np.vstack((rr[:,-1],top_nodes));tops=tops[np.argsort(tops[:,2])];tops=np.unique(tops,axis=0);tops=tops[np.argsort(tops[:,2])];PATCH_TOP=tops[:,[2,0]]
 refined=[];changes=0
 def score(q):
  worst=0.
  for ids in [[0,1,2],[0,2,3]]:
   tri=q[ids]
   for bary in [[1/3]*3,[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]:
    p=np.array(bary)@tri;worst=max(worst,abs(p[0]-source_x(p[1],p[2])))
  return worst
 for p in out:
  q=p['v'][[0,2,6,4]];old=score(q)
  def angle(q):
   a=np.cross(q[1]-q[0],q[2]-q[0]);b=np.cross(q[2]-q[0],q[3]-q[0]);den=np.linalg.norm(a)*np.linalg.norm(b)
   return float(np.degrees(np.arccos(np.clip(a@b/den,-1,1)))) if den>1e-12 else 0.
  if old<.028 and angle(q)<3.5:refined.append(p);continue
  edge=(q+np.roll(q,-1,axis=0))/2;centre=q.mean(0);rawcentre=source_x(centre[1],centre[2]);options=[]
  for cx in [centre[0],rawcentre,(centre[0]+rawcentre)/2]:
   c=centre.copy();c[0]=cx;sub=[np.array([q[i],edge[i],c,edge[i-1]]) for i in range(4)];sub=[min([a,np.roll(a,1,axis=0)],key=lambda a:score(a)+.0001*angle(a)) for a in sub];err=max(map(score,sub));bend=max(map(angle,sub));options.append((err,bend,sub))
  valid=[o for o in options if o[0]<=max(.031,old+.002)];new,bend,sub=min(valid or options,key=lambda o:o[1]+o[0]*30)
  if new<old*.80 or new<.025 or bend<angle(q)*.7:
   for a in sub:
    pp=copy.deepcopy(p);pp['v']=native(a);pp['local_curvature_refinement']=True;refined.append(pp)
   changes+=1
  else:refined.append(p)
 out=refined
 report=dict(stations=zz.tolist(),maximum_node_adjustment_m=float(max(abs(fit.x-original))),surface_fit_rms_m=float(np.sqrt(np.mean((spline(zs,tt)-values)**2))),parts=len(out),local_curvature_refinements=changes)
 return out,report

def compact_bow_sides():
 out=[]
 # The user requested the V3-style flush flat bow, without a raised board
 # or tip ring. The closed hull and blue deck strip provide this surface.
 return out
 def emit(q,meta):
  q=np.array(q,float);inner=np.maximum(q[:,0]-.08,0)
  if q[:,0].max()<.08 or (q[:,0].max()<.40 and q[:,2].min()>118.75):add(out,native(q),'Restored original bow side end','Hull above waterline',HULL,full_beam_tip=True,**meta)
  else:
   for side in [1,-1]:
    v=native(q,inner)*[side,1,1]
    if side==-1:v=v[[6,7,2,3,4,5,0,1]]
    add(out,v,'Restored original straight bow side','Hull above waterline',HULL,side=side,**meta)
 end=max(p['poly'].bounds[3] for p in pieces if p['zone']=='bow_side')
 zz=np.array([90,95,101.3415,102.5,103.1,103.8,104.6,105.3,106.,106.675,107.,108.,112.5975,115.395,118.,118.7895,119.0175,end]);zz=np.unique(zz[zz<=end])
 rr=[]
 for z in zz:
  top=min(deck(z)+.3,max((r['poly'].intersection(LineString([(-20,z),(20,z)])).bounds[2] for r in raw if not r['poly'].intersection(LineString([(-20,z),(20,z)])).is_empty),default=deck(z)))
  bot=deck(z)-THICK;rr.append(np.array([[source_x(bot,z),bot,z],[source_x(top-.00001,z),top,z]]))
 for a,b in zip(rr,rr[1:]):emit(np.array([b[1],b[0],a[0],a[1]]),dict(zone='bow_side',source_exact=False,source_aligned=True))
 # The tip keeps the same overall straight side termination; small holes
 # and rolled details are deliberately omitted.
 return out

def simple_anchor():
 global ANCHOR_TOP,ANCHOR_ROWS
 za,zb=102.5,107.;control=np.array([za,103.6,104.75,105.9,zb]);zz=np.linspace(za,zb,7);tt=np.array([0,.4,1.]);rows=[];out=[]
 widths=np.array([[source_x(deck(z)-2.+t*(2.-THICK),z) for t in tt] for z in control]);floor_curve=PchipInterpolator(control,widths[:,0]);top_curve=PchipInterpolator(control,widths[:,-1])
 for z in zz:
  u=(z-za)/(zb-za);floor=float(floor_curve(z));top=float(top_curve(z));ys=deck(z)-2.+tt*(2.-THICK);xx=floor+tt*(top-floor);xx[1]+=u**4*((top-.175*(ys[-1]-ys[1]))-xx[1]);rows.append(np.c_[xx,ys,np.full(len(ys),z)])
 for k,(a,b) in enumerate(zip(rows,rows[1:])):
  for j in range(len(a)-1):add(out,native([b[j+1],b[j],a[j],a[j+1]]),'Simplified closed anchor recess','Hull above waterline',HULL,zone='anchor_simple',anchor_station=k,anchor_level=j)
 ANCHOR_ROWS=np.array(rows);ANCHOR_TOP=np.array([[r[-1,2],r[-1,0]] for r in rows]);return out
 # Retain the actual source tip, including its original flat side termination.
 for p in quads:
  if p['zone']!='bow_side' or p['q'][:,1].max()<118.:continue
  parts=[(p['q'],p['planes'][0])] if len(p['planes'])==1 else [(p['q'][[0,1,2]],p['planes'][0]),(p['q'][[0,2,3]],p['planes'][1])]
  for q,plane in parts:
   poly=Polygon(q).intersection(box(-20,118.,20,120))
   for g in polys(poly):
    ring=simplify_ring(np.array(g.exterior.coords)[:-1],1e-7)
    rings=[ring] if len(ring)<=4 else [np.array(t.exterior.coords)[:3] for t in triangulate(g) if g.covers(t.representative_point())]
    for yz in rings:
     if Polygon(yz).area/max(Polygon(yz).length,1e-9)<.00005:continue
     if len(yz)==3:yz=np.vstack((yz,(yz[0]+yz[2])/2))
     emit(np.c_[np.maximum(0,np.c_[yz,np.ones(4)]@plane),yz],dict(zone='bow_side',source_exact=True,source_indices=sorted(set(p['sources'])),restored_flat_tip=True))
 return out

def deck_mesh():
 # Use real source intersections for support and exterior edges. Preserve
 # the already coherent one-piece centre at the anchor recess.
 zvalues=[]
 for p in pieces:
  if p['zone']!='core':continue
  for a,b in zip(np.array(p['poly'].exterior.coords)[:-1],np.array(p['poly'].exterior.coords)[1:]):
   if max(abs(a[0]-(deck(a[1])-THICK)),abs(b[0]-(deck(b[1])-THICK)))<.00002:zvalues.extend([a[1],b[1]])
 grid=np.unique(np.round(np.r_[zvalues,ZDECK,102.5,107,ANCHOR_TOP[:,0] if ANCHOR_TOP is not None else []],7));grid=grid[(grid>=zd[0])&(grid<=zd[-1])];rows=[]
 for z in grid:
  y=deck(z);wb=source_x(y-THICK,z);wt=source_x(y-.00001,z)
  if PATCH_TOP is not None and 14<=z<=102.5:wb=float(np.interp(z,PATCH_TOP[:,0],PATCH_TOP[:,1]))
  if ANCHOR_TOP is not None and 102.5<=z<=107.:wb=float(np.interp(z,ANCHOR_TOP[:,0],ANCHOR_TOP[:,1]));wt=wb
  if wb<.000001 and wt<.000001:continue
  shell=0.;ob=max(0,wb-shell);ot=max(0,wt-shell);inner=max(0,min(wt-.40,wb-.10))
  rows.append([z,y,wb,wt,ob,ot,inner])
 rows=np.array(rows);out=[]
 # Preserve contour changes but discard collinear numeric knots from the OBJ.
 def reduce(ids):
  if len(ids)<=2:return list(ids)
  a,b=ids[0],ids[-1];u=(rows[ids,0]-rows[a,0])/(rows[b,0]-rows[a,0]);pred=rows[a]+u[:,None]*(rows[b]-rows[a]);err=np.max(abs(rows[ids,1:]-pred[:,1:]),axis=1);j=int(np.argmax(err))
  if err[j]<=.0002:return [a,b]
  return reduce(ids[:j+1])[:-1]+reduce(ids[j:])
 cut=[0]+[int(np.argmin(abs(rows[:,0]-z))) for z in [102.5,107,118] if rows[:,0].min()<z<rows[:,0].max()]+[len(rows)-1];keep=[]
 for a,b in zip(cut,cut[1:]):keep+=reduce(np.arange(a,b+1))[:-1]
 rows=rows[sorted(set(keep+[len(rows)-1]))]
 def reduce_wood(ids):
  if len(ids)<=2:return list(ids)
  a,b=ids[0],ids[-1];u=(rows[ids,0]-rows[a,0])/(rows[b,0]-rows[a,0]);y=rows[a,1]+u*(rows[b,1]-rows[a,1]);w=rows[a,6]+u*(rows[b,6]-rows[a,6]);err=np.maximum(abs(rows[ids,1]-y)/.00003,abs(rows[ids,6]-w)/.008);j=int(np.argmax(err))
  if err[j]<=1:return [a,b]
  return reduce_wood(ids[:j+1])[:-1]+reduce_wood(ids[j:])
 cut=[0]+[int(np.argmin(abs(rows[:,0]-z))) for z in [102.5,107,118] if rows[:,0].min()<z<rows[:,0].max()]+[len(rows)-1];keep=[]
 for a,b in zip(cut,cut[1:]):keep+=reduce_wood(np.arange(a,b+1))[:-1]
 woodrows=rows[sorted(set(keep+[len(rows)-1]))].copy();rows[:,6]=np.interp(rows[:,0],woodrows[:,0],woodrows[:,6])
 def cell(a,b,kind,side=None):
  za,ya,ba,ta,boa,toa,ia=a;zb,yb,bb,tb,bob,tob,ib=b
  if kind=='wood':at,ab,bt,bb2=ia,ia,ib,ib;ai,abi,bi,bbi=-ia,-ia,-ib,-ib
  elif kind=='end':at,ab,bt,bb2=toa,boa,tob,bob;ai,abi,bi,bbi=-toa,-boa,-tob,-bob
  else:at,ab,bt,bb2=toa,boa,tob,bob;ai,abi,bi,bbi=ia,ia,ib,ib
  v=np.array([[bt,yb,zb],[bi,yb,zb],[bb2,yb-THICK,zb],[bbi,yb-THICK,zb],[at,ya,za],[ai,ya,za],[ab,ya-THICK,za],[abi,ya-THICK,za]])
  if side==-1:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
  return v
 for a,b in zip(rows,rows[1:]):
  if max(a[-1],b[-1])<1e-6:add(out,cell(a,b,'end'),'Blue deck end','Deck perimeter',HULL)
  else:
   for side in [1,-1]:add(out,cell(a,b,'edge',side),'Source-fitted blue deck outer edge','Deck perimeter',HULL,side=side)
 for a,b in zip(woodrows,woodrows[1:]):add(out,cell(a,b,'wood'),'Single wooden main deck','Single main deck',WOOD,deckType='Wooden')
 # Merge adjacent truly planar spans in all three deck strips.
 for group,side in [('Single main deck',None),('Deck perimeter',1),('Deck perimeter',-1)]:
  pp=sorted([p for p in out if p['group']==group and p.get('side')==side],key=lambda p:p['v'][:,2].min());merged=[]
  for p in pp:
   if merged:
    a=merged[-1];va=a['v'];vb=p['v'];za=va[:,2].min();zb=vb[:,2].max();zm=va[:,2].max()
    if abs(zm-vb[:,2].min())<1e-6 and zb-za<24 and not 102.5<zm<107:
     pred=va[4:]+(vb[:4]-va[4:])*(zm-za)/(zb-za)
     if np.max(np.linalg.norm(pred-va[:4],axis=1))<.00003:a['v']=np.vstack((vb[:4],va[4:]));continue
   merged.append(copy.deepcopy(p))
  ids={id(p) for p in pp};out=[p for p in out if id(p) not in ids]+merged
 # This central deck section stays one editable solid; shoulder fillers
 # terminate at it and share the same top plane.
 selected=[p for p in out if p['group']=='Single main deck' and p['v'][:,2].min()>=102.5-1e-6 and p['v'][:,2].max()<=107+1e-6]
 if len(selected)>1:
  za=min(p['v'][:,2].min() for p in selected);zb=max(p['v'][:,2].max() for p in selected);w=min(abs(p['v'][:,0]).min() for p in selected);ids={id(p) for p in selected};out=[p for p in out if id(p) not in ids]
  a=np.array([za,deck(za),w,w,w,w,w]);b=np.array([zb,deck(zb),w,w,w,w,w]);add(out,cell(a,b,'wood'),'One-piece anchor central deck','Single main deck',WOOD,deckType='Wooden',anchor_center=True)
  for p in selected:
   v=p['v'];aa=np.array([v[4,2],v[4,1],v[6,0],v[4,0],v[6,0],v[4,0],w]);bb=np.array([v[0,2],v[0,1],v[2,0],v[0,0],v[2,0],v[0,0],w])
   for side in [1,-1]:add(out,cell(aa,bb,'edge',side),'Anchor wood shoulder','Single main deck',WOOD,deckType='Wooden',side=side)
 return out,rows

def build_geometry():
 patch,proof=smooth_mid();core=[p for p in HP if not (p['group']=='Hull above waterline' and np.array(p['v'])[:,2].min()>=14-1e-6 and np.array(p['v'])[:,2].max()<=72+1e-6)];core+=patch
 core+=simple_anchor()
 # Shared boundary nodes follow the simplified pocket exactly, so the
 # surrounding source body needs neither narrow filler strips nor gaps.
 for p in core:
  if p.get('zone')!='core':continue
  moved=False
  for q in p['v']:
   y,z=q[1],q[2];new=None
   if 102.5-.00001<=z<=107.+.00001 and abs(y-(deck(z)-2.))<.00002:new=float(np.interp(z,ANCHOR_ROWS[:,0,2],ANCHOR_ROWS[:,0,0]))
   for idx,edge in [(0,102.5),(-1,107.)]:
    if abs(z-edge)<.00002 and deck(z)-2.-.00001<=y<=deck(z)-THICK+.00001:new=float(np.interp(y,ANCHOR_ROWS[idx,:,1],ANCHOR_ROWS[idx,:,0]))
   if new is not None:q[0]=np.sign(q[0])*new;moved=True
  if moved:p['anchor_boundary_fit']=True;p['source_exact']=False
 DP,rows=deck_mesh();bw=compact_bow_sides();print('source core',len(core),'restored bow side',len(bw),'deck',len(DP),'total',870+len(core)+len(bw)+len(DP),flush=True);(D/'smoothing_report.json').write_text(json.dumps(proof,indent=2),'utf8')
 return core+bw,DP,rows
