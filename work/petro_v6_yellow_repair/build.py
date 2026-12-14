from pathlib import Path
import sys,json,copy,collections,hashlib,math,xml.etree.ElementTree as E
import numpy as np
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,triangulate
from shapely.strtree import STRtree
import geometry as G
N=G.N;D=Path(__file__).parent;V5=D.parent/'petro_v5_source_repair'
root=E.parse(D/'input.na').getroot();ship=root.find('ship');current={int(e.get('instanceId')):e for e in ship.findall('part')}
old=json.loads((V5/'parts.json').read_text('utf8'))
for p in old:p['v']=N.read701(current[p['instanceId']])
frozen=[p for p in old if p.get('stern_frozen')];frozen_ids={p['instanceId'] for p in frozen}
assert len(frozen)==520

patch,proof=G.smooth_mid();anchors=G.simple_anchor();new=[];removed=set();retained=[];changed=[]
new+=patch+anchors
underold=[p for p in old if p['group']=='Hull below waterline' and p['instanceId'] not in frozen_ids]
underids={p['instanceId'] for p in underold}

# A conforming Y/Z grid replaces the source's long, narrow underwater
# facets. Only exterior boundary cells can become triangles.
polylist=[]
for p in underold:
 for t in p['v'][N.F[[6,7]]]:
  q=Polygon(t[:,[1,2]])
  if q.area>1e-10:polylist.append(q)
under_domain=unary_union(polylist).buffer(.00008).buffer(-.00008).simplify(.0005,preserve_topology=True)
zgrid=np.unique(np.r_[-85,-82,-78.744003,np.arange(-78,2.01,4),np.arange(2,80.01,6),np.arange(80,100.01,2.5),np.arange(100,108.01,1),np.arange(108,111.01,.25),np.arange(111,116.01,1),np.arange(116,118.01,1),118.0])
ys=np.array([-8.04452,-7.8,-7.35,-6.7,-5.8,-4.7,-3.3,-1.7,-.1])
under_domain=under_domain.intersection(box(-20,-120,20,118.0));full_under_domain=under_domain;cells=[]
for a,b in zip(zgrid,zgrid[1:]):
 if a>=108.-.00001:continue
 local_ys=np.sort(np.r_[ys,[-5.25,-4.] if b<=2.00001 else [],[-2.5] if b<=-53.99999 else []])
 for low,high in zip(local_ys,local_ys[1:]):
  for p in G.polys(under_domain.intersection(box(low,a,high,b))):
   q=np.array(p.simplify(.001,preserve_topology=True).exterior.coords)[:-1]
   if len(q)<3 or Polygon(q).area<1e-8:continue
   if len(q)<=4 and Polygon(q).convex_hull.area-Polygon(q).area<1e-7:cells.append(q)
   else:
    for t in triangulate(Polygon(q)):
     if Polygon(q).covers(t.representative_point()):cells.append(np.array(t.exterior.coords)[:3])
for i in range(len(cells)):
 if cells[i] is None or np.ptp(cells[i][:,1])>=.1:continue
 tiny=Polygon(cells[i]);options=[]
 for j,q in enumerate(cells):
  if j==i or q is None:continue
  other=Polygon(q)
  if tiny.distance(other)>.0001 or tiny.boundary.intersection(other.boundary).length<.001:continue
  union=tiny.union(other).simplify(.001,preserve_topology=True)
  if union.geom_type=='Polygon' and len(union.exterior.coords)<=5 and union.convex_hull.area-union.area<1e-7:options.append((union.area,j,union))
 if options:
  _,j,union=min(options,key=lambda x:x[0]);cells[i]=np.array(union.exterior.coords)[:-1];cells[j]=None
cells=[q for q in cells if q is not None]
def emit(q,label,zone,group=G.HULL,color=G.UNDER,**kw):
 q=np.array(q,float)
 if len(q) not in [3,4]:return
 xyz=np.c_[[G.source_x(y,z) for y,z in q],q]
 for node in xyz:
  x,y,z=node
  if (abs(z-2.)<.00002 and min(abs(y+5.25),abs(y+4.))<.00002) or (abs(z+54)<.00002 and abs(y+2.5)<.00002):
   j=np.searchsorted(ys,y)-1;node[0]=np.interp(y,ys[j:j+2],[G.source_x(ys[j],z),G.source_x(ys[j+1],z)])
 # Source queries may fall a few micrometres outside the silhouette.
 for i,(x,y,z) in enumerate(xyz):
  if z>109.4 and y<-.105 and under_domain.boundary.distance(Point(y,z))<.002:
   xyz[i,0]=0.;continue
  if x<1e-6:
   pt=Point(y,z);near=under_domain.exterior if under_domain.geom_type=='Polygon' else under_domain.boundary
   if near.distance(pt)<.001:
    xyz[i,0]=G.source_x(y+.00015,z)
 if len(xyz)==3:xyz=np.vstack((xyz,(xyz[0]+xyz[2])/2))
 v=G.native(xyz)
 if N.volume(v)>1e-7:new.append(dict(v=v,label=label,zone=zone,group=group,color=color,physics=True,**kw))
for q in cells:emit(q,'Orthogonal fair underwater body','under_grid','Hull below waterline')

def warp(q):
 a=np.cross(q[1]-q[0],q[2]-q[0]);b=np.cross(q[2]-q[0],q[3]-q[0]);la,lb=np.linalg.norm(a),np.linalg.norm(b);length=la*lb
 if min(la,lb)<max(la,lb)*.01:return 0.
 return float(np.degrees(np.arccos(np.clip(a@b/length,-1,1)))) if length>1e-8 else 0.
def fair_splits(parts,zone,limit,budget):
 result=[];splits=0
 ordered=sorted(parts,key=lambda p:warp(np.array(p['v'])[[0,2,6,4]]) if p.get('zone')==zone else -1,reverse=True)
 for p in ordered:
  pending=[p]
  while pending:
   a=pending.pop();q=np.array(a['v'])[[0,2,6,4]];oldangle=warp(q)
   if a.get('zone')!=zone or oldangle<=limit or splits>=budget:result.append(a);continue
   edge=(q+np.roll(q,-1,axis=0))/2;options=[]
   for sub in [[np.array([q[0],edge[0],edge[2],q[3]]),np.array([edge[0],q[1],q[2],edge[2]])],[np.array([q[0],q[1],edge[1],edge[3]]),np.array([edge[3],edge[1],q[2],q[3]])]]:
    if min(np.ptp(v[:,2]) for v in sub)<.12:continue
    options.append((max(map(warp,sub)),sub))
   if not options:result.append(a);continue
   angle,sub=min(options,key=lambda x:x[0])
   if angle>oldangle*.80:result.append(a);continue
   for q2 in sub:
    b=copy.deepcopy(a);b['v']=G.native(q2);b['curvature_split']=True;pending.append(b)
   splits+=1
 return result
new=fair_splits(new,'under_grid',7.,55)
new=fair_splits(new,'anchor_simple',10.,24)

# A diagonal loft closes the underwater stem as continuous quadrangles.
# Clipping a vertical grid into that narrow nose made avoidable wedges.
front_rows=[];front_ys=ys.copy();front_ys[0]=full_under_domain.bounds[0]
for y in front_ys:
 strip=full_under_domain.intersection(box(y-.0002,108.,y+.0002,120.))
 assert not strip.is_empty,(y,'Missing forward hull section')
 stem=strip.bounds[3];assert stem>108.
 zz=108.+np.array([0,.22,.45,.66,.84,1])*(stem-108.);xx=[]
 for j,z in enumerate(zz):
  x=G.source_x(y,z)
  if j==len(zz)-1:x=0.
  elif x<1e-6:x=G.source_x(y+.00015,z)
  xx.append(x)
 front_rows.append(np.c_[xx,np.full(len(zz),y),zz])
for a,b in zip(front_rows,front_rows[1:]):
 for j in range(len(a)-1):
  G.add(new,G.native([b[j+1],a[j+1],a[j],b[j]]),'Continuous diagonal underwater stem','Hull below waterline',G.UNDER,zone='under_stem')
new=fair_splits(new,'under_stem',8.,20)

# Conform the upper underwater strip to the original waterline edge.
# Keep the five original color bands and their fields intact.
lower=[];upper=[]
for p in new:
 if p.get('zone') not in ['under_grid','under_stem']:continue
 for q in p['v']:
  if q[0]>=0 and abs(q[1]+1.7)<.0001:lower.append([q[2],q[0]])
lower=np.array(sorted(set(tuple(np.round(q,6)) for q in lower)))
for p in old:
 if p['group']!='Waterline 5 layers' or p['color']!=G.PAL[0]:continue
 for q in p['v']:
  if q[0]>=0 and abs(q[1]+.1)<.0002 and q[2]>=lower[0,0]-.0002:upper.append([q[2],q[0]])
def ordered_line(points):
 buckets=collections.defaultdict(list)
 for z,x in points:buckets[round(float(z),4)].append(x)
 return np.array([[z,float(np.mean(xs))] for z,xs in sorted(buckets.items())])
lower=ordered_line(lower);upper=ordered_line(upper)
join_z=float(min(zgrid[zgrid>lower[0,0]+.0002]));lower=np.vstack(([join_z,np.interp(join_z,lower[:,0],lower[:,1])],lower[lower[:,0]>join_z+.0001]));upper=np.vstack(([join_z,np.interp(join_z,upper[:,0],upper[:,1])],upper[upper[:,0]>join_z+.0001]))
new=[p for p in new if not (p.get('zone') in ['under_grid','under_stem'] and p['v'][:,1].max()>-1.7+.00001 and p['v'][:,2].min()>=join_z-.0001)]
left=np.c_[lower[:,1],np.full(len(lower),-1.7),lower[:,0]];right=np.c_[upper[:,1],np.full(len(upper),-.1),upper[:,0]]
i=j=0;tl=(left[:,2]-left[0,2])/(left[-1,2]-left[0,2]);tr=(right[:,2]-right[0,2])/(right[-1,2]-right[0,2])
while i<len(left)-1 or j<len(right)-1:
 if i==len(left)-1:q=[left[i],right[j],right[j+1]];j+=1
 elif j==len(right)-1:q=[left[i],right[j],left[i+1]];i+=1
 elif abs(tl[i+1]-tr[j+1])<.008 or (i==len(left)-2 and j==len(right)-2):q=[left[i],right[j],right[j+1],left[i+1]];i+=1;j+=1
 elif tl[i+1]<tr[j+1]:q=[left[i],right[j],left[i+1]];i+=1
 else:q=[left[i],right[j],right[j+1]];j+=1
 q=np.array(q)
 if len(q)==3:q=np.vstack((q,(q[0]+q[2])/2))
 G.add(new,G.native(q),'Continuous join to original waterline','Hull below waterline',G.UNDER,zone='under_top_join')

# The additional screenshot includes the lower forward side beyond the
# earlier yellow seam. Give that entire flank short, regular stations too.
fore_region=box(1.4,72.,20.,102.5);fore_rows=[]
def fore_x(y,z):
 if abs(z-102.5)<.0001 and y>=G.deck(z)-2.-.0001:return float(np.interp(y,G.ANCHOR_ROWS[0,:,1],G.ANCHOR_ROWS[0,:,0]))
 return G.source_x(y,z)
for z in np.r_[72.,np.arange(73.5,102.01,1.5),102.5]:
 top=G.deck(z)-G.THICK;knuckles=[];line=LineString([(top-.5,z),(top+.1,z)])
 for r in G.raw:
  if abs(r['plane'][0])>.025:continue
  hit=r['poly'].intersection(line)
  if hit.geom_type=='LineString' and not hit.is_empty and hit.length>.04:knuckles.append(np.array(hit.coords)[:,0].min())
 k=max(3.61,min(knuckles,default=top));yy=[1.4,3.3,k,top]
 if z in [72.,102.5]:
  for r in G.raw:
   hit=r['poly'].intersection(LineString([(1.4,z),(top,z)]))
   if hit.geom_type=='LineString' and not hit.is_empty:yy.extend(np.array(hit.coords)[:,0])
  if z==102.5:yy.extend(G.ANCHOR_ROWS[0,:,1])
 yy=np.array(sorted(set(round(float(y),6) for y in yy if 1.4-.00001<=y<=top+.00001)))
 # Remove near-duplicate height knots without creating a narrow strip.
 yy=np.array([y for j,y in enumerate(yy) if j==0 or y-yy[j-1]>.002])
 fore_rows.append(np.array([[fore_x(y,z),y,z] for y in yy]))
for left,right in zip(fore_rows,fore_rows[1:]):
 i=j=0;tl=(left[:,1]-1.4)/(left[-1,1]-1.4);tr=(right[:,1]-1.4)/(right[-1,1]-1.4)
 while i<len(left)-1 or j<len(right)-1:
  if i==len(left)-1:q=[left[i],right[j],right[j+1]];j+=1
  elif j==len(right)-1:q=[left[i],right[j],left[i+1]];i+=1
  elif abs(tl[i+1]-tr[j+1])<.12 or (i==len(left)-2 and j==len(right)-2):q=[left[i],right[j],right[j+1],left[i+1]];i+=1;j+=1
  elif tl[i+1]<tr[j+1]:q=[left[i],right[j],left[i+1]];i+=1
  else:q=[left[i],right[j],right[j+1]];j+=1
  q=np.array(q)
  if len(q)==3:q=np.vstack((q,(q[0]+q[2])/2))
  G.add(new,G.native(q),'Short regular forward side panels','Hull above waterline',G.HULL,zone='fore_side')
G.PATCH_TOP=np.vstack((G.PATCH_TOP,np.array([[r[-1,2],r[-1,0]] for r in fore_rows[1:]])))
new=fair_splits(new,'fore_side',7.,12)

# Keep the tip slender, but use meaningful stations instead of centimetre
# rings. The first section preserves the actual old cross-section.
tip_start=118.;tip_end=119.33;tip_z=np.array([118.,118.55,118.95,119.18,tip_end]);proj=unary_union([r['poly'].intersection(G.CORE) for r in G.raw])
line=LineString([(-20,tip_start),(20,tip_start)]);limits=proj.intersection(line).bounds;bottom0,top0=limits[0],G.deck(tip_start)-G.THICK
ycontrol=[bottom0,top0,top0-.4]
for r in G.raw:
 q=r['poly'].intersection(line)
 if q.geom_type=='LineString' and not q.is_empty:ycontrol.extend(np.array(q.coords)[:,0])
ycontrol=np.array(sorted(set(round(y,7) for y in ycontrol if bottom0-.00001<=y<=top0+.00001)))
points=np.array([[G.source_x(y,tip_start),y] for y in ycontrol]);tip_top_width=G.source_x(top0,tip_start)
for q in points:
 if q[1]>=top0-.4:q[0]=tip_top_width-.175*(top0-q[1])
def rdp(ids):
 a,b=points[ids[0]],points[ids[-1]];delta=b-a;offset=points[ids]-a;dist=np.abs(offset[:,0]*delta[1]-offset[:,1]*delta[0])/max(np.linalg.norm(delta),1e-10);j=int(np.argmax(dist))
 if dist[j]<.003:return [ids[0],ids[-1]]
 return rdp(ids[:j+1])[:-1]+rdp(ids[j:])
keep=rdp(list(range(len(points))));tt=(points[keep,1]-bottom0)/(top0-bottom0);start_widths=points[keep,0];start_widths=np.maximum.accumulate(start_widths);start_widths=np.minimum(start_widths,start_widths[-1]);normalized=start_widths/max(start_widths[-1],1e-9)
rows=[]
for z in tip_z:
 bounds=proj.intersection(LineString([(-20,z),(20,z)])).bounds;bot=bounds[0];top=G.deck(z)-G.THICK;width=G.source_x(top,z) if z<tip_end-.00001 else .035
 if z==tip_end:bot=top-(rows[-1][-1,1]-rows[-1][0,1])*width/rows[-1][-1,0]
 yy=bot+tt*(top-bot);xx=normalized*width;rows.append(np.c_[xx,yy,np.full(len(yy),z)])
for a,b in zip(rows,rows[1:]):
 for j in range(len(a)-1):
  q=np.array([b[j+1],b[j],a[j],a[j+1]]);G.add(new,G.native(q),'Rounded sharp bow tip','Hull above waterline',G.HULL,zone='tip_loft')
new=fair_splits(new,'tip_loft',12.,18)

def clipped_old(p,zmax):
 # Clip the actual two native triangles; the remaining surfaces and all
 # four-face contact edges retain their existing positions.
 v=p['v'];out=[]
 for t in v[N.F[[6,7]]]:
  yz=t[:,[1,2]];poly=Polygon(yz)
  if poly.area<1e-10:continue
  plane=np.linalg.solve(np.c_[yz,np.ones(3)],t[:,0])
  for g in G.polys(poly.intersection(box(-20,-130,20,zmax))):
   q=G.simplify_ring(np.array(g.exterior.coords)[:-1],.00001)
   if len(q) not in [3,4]:continue
   xyz=np.c_[np.c_[q,np.ones(len(q))]@plane,q]
   for node in xyz:
    if abs(node[2]-tip_start)<.0001:node[0]=np.interp(node[1],rows[0][:,1],rows[0][:,0])
   if len(xyz)==3:xyz=np.vstack((xyz,(xyz[0]+xyz[2])/2))
   o=copy.deepcopy(p);o.pop('instanceId',None);o['v']=G.native(xyz);o['zone']='tip_join';o['label']='Preserved forebody trimmed at tip join';out.append(o)
 return out

def fore_outside(p):
 out=[]
 v=p['v'].copy()
 for edge in [72.,102.5]:v[abs(v[:,2]-edge)<.0002,2]=edge
 for t in v[N.F[[6,7]]]:
  yz=t[:,[1,2]];poly=Polygon(yz)
  if poly.area<1e-9:continue
  plane=np.linalg.solve(np.c_[yz,np.ones(3)],t[:,0])
  for g in G.polys(poly.difference(fore_region)):
   q=np.array(g.simplify(.00001,preserve_topology=True).exterior.coords)[:-1]
   rings=[q] if len(q)<=4 else [np.array(tr.exterior.coords)[:3] for tr in triangulate(g) if g.covers(tr.representative_point())]
   for q in rings:
    xyz=np.c_[np.c_[q,np.ones(len(q))]@plane,q]
    for node in xyz:
     if abs(node[2]-102.5)<.0001 and node[1]>=G.deck(102.5)-2-.0001:node[0]=fore_x(node[1],102.5)
    if len(xyz)==3:xyz=np.vstack((xyz,(xyz[0]+xyz[2])/2))
    o=copy.deepcopy(p);o.pop('instanceId',None);o['v']=G.native(xyz);o['zone']='fore_join';o['label']='Forward flank contact transition';out.append(o)
 return out

for p in old:
 i=p['instanceId'];v=p['v']
 if i in frozen_ids:retained.append(p);continue

 if p['group']=='Hull above waterline' and not p.get('zone','').startswith('smooth_mid') and any(Polygon(t[:,[1,2]]).intersection(fore_region).area>1e-7 for t in v[N.F[[6,7]]]):
  new+=fore_outside(p);removed.add(i);continue
 replace=p.get('zone','').startswith('smooth_mid') or p.get('zone')=='anchor_simple' or i in underids or p['group'] in ['Deck perimeter','Single main deck']
 if p['group'] not in ['Deck perimeter','Single main deck'] and v[:,2].max()>tip_start+.00001:
  replace=True
  if v[:,2].min()<tip_start-.00001:new+=clipped_old(p,tip_start)
 if replace:removed.add(i);continue
 if p.get('anchor_boundary_fit'):
  p=copy.deepcopy(p)
  for q in p['v']:
   y,z=q[1],q[2];value=None
   if 102.5-.0002<=z<=107.+.0002 and abs(y-(G.deck(z)-2))<.0002:value=np.interp(z,G.ANCHOR_ROWS[:,0,2],G.ANCHOR_ROWS[:,0,0])
   for idx,edge in [(0,102.5),(-1,107.)]:
    if abs(z-edge)<.0002 and G.deck(z)-2.-.0002<=y<=G.deck(z)-G.THICK+.0002:value=np.interp(y,G.ANCHOR_ROWS[idx,:,1],G.ANCHOR_ROWS[idx,:,0])
   if value is not None:q[0]=np.sign(q[0])*value
  p.pop('instanceId',None);new.append(p);removed.add(i)
 else:retained.append(p)

# Rebuild only the forward deck; the approved aft deck is literal XML.
deckparts,_=G.deck_mesh();locked_deck=[p for p in frozen if p['group'] in ['Single main deck','Deck perimeter']]
for group,side in [('Single main deck',None),('Deck perimeter',1),('Deck perimeter',-1)]:
 oldstrip=[p for p in locked_deck if p['group']==group and p.get('side')==side]
 end=max(oldstrip,key=lambda p:p['v'][:,2].max());boundary=end['v'][:,2].max()
 pp=sorted([copy.deepcopy(p) for p in deckparts if p['group']==group and p.get('side')==side and p['v'][:,2].max()>boundary+.0001 and p['v'][:,2].min()<118],key=lambda p:p['v'][:,2].min())
 if pp:pp[0]['v'][4:]=end['v'][:4]
 for p in pp:
  if p['v'][:,2].max()>118:
   v=p['v'];za=v[4,2];zb=v[0,2];v[:4]=v[4:]+(v[:4]-v[4:])*(118-za)/(zb-za)
  new.append(p)
new.extend(copy.deepcopy(p) for p in deckparts if p['group']=='Single main deck' and p.get('side') in [1,-1])
for za,zb in zip(tip_z,tip_z[1:]):
 wa=rows[list(tip_z).index(za)][-1,0];wb=rows[list(tip_z).index(zb)][-1,0]
 def row(z,w):return np.array([z,G.deck(z),w,w,w,w,max(0,w-.4)])
 a,b=row(za,wa),row(zb,wb)
 # Native blue cap and independent wooden top form one physical layer.
 def deckcell(a,b,kind,side=None):
  za,ya,_,_,wa,_,ia=a;zb,yb,_,_,wb,_,ib=b
  if kind=='wood':at,bt,ai,bi=ia,ib,-ia,-ib
  elif kind=='cap':at,bt,ai,bi=wa,wb,-wa,-wb
  else:at,bt,ai,bi=wa,wb,ia,ib
  v=np.array([[bt,yb,zb],[bi,yb,zb],[bt,yb-.1,zb],[bi,yb-.1,zb],[at,ya,za],[ai,ya,za],[at,ya-.1,za],[ai,ya-.1,za]])
  if side==-1:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
  return v
 if max(a[-1],b[-1])<1e-7:G.add(new,deckcell(a,b,'cap'),'Simple blue bow cap','Deck perimeter',G.HULL,zone='tip_deck')
 else:
  G.add(new,deckcell(a,b,'wood'),'Independent wooden bow deck','Single main deck',G.WOOD,deckType='Wooden',zone='tip_deck')
  for side in [1,-1]:G.add(new,deckcell(a,b,'edge',side),'Flush blue bow edge','Deck perimeter',G.HULL,side=side,zone='tip_deck')

# Keep the highlighted upper outer edge in one continuous plane per
# station, directly against the blue deck edge, with no diagonal wedge.
rim_controls=[]
for p in new:
 if p['group']=='Deck perimeter' and p.get('side')==1:
  for q in p['v'][[2,6]]:
   if 107.-.0001<=q[2]<=118.+.0001:rim_controls.append([q[2],q[0]])
rim_controls+= [[107.,G.ANCHOR_ROWS[-1,-1,0]],[118.,rows[0][-1,0]]]
for control in rim_controls:
 near=G.ZDECK[int(np.argmin(abs(G.ZDECK-control[0])))]
 if abs(near-control[0])<.1:control[0]=near
rim_controls=ordered_line(rim_controls)
rz=np.unique(np.r_[rim_controls[:,0],G.ZDECK[(G.ZDECK>107)&(G.ZDECK<118)]]);rz=rz[(rz>=107)&(rz<=118)]
rim_region=Polygon([(G.deck(z)-.5,z) for z in rz]+[(G.deck(z)-.1,z) for z in rz[::-1]])
def rim_x(y,z):return float(np.interp(z,rim_controls[:,0],rim_controls[:,1])-.175*(G.deck(z)-.1-y))
def trim_rim(p):
 out=[];v=np.array(p['v']).copy()
 for edge in [107.,118.]:v[abs(v[:,2]-edge)<.0002,2]=edge
 for t in v[N.F[[6,7]]]:
  yz=t[:,[1,2]];poly=Polygon(yz)
  if poly.area<1e-9:continue
  plane=np.linalg.solve(np.c_[yz,np.ones(3)],t[:,0])
  for g in G.polys(poly.difference(rim_region)):
   ring=G.simplify_ring(np.array(g.simplify(.00001,preserve_topology=True).exterior.coords)[:-1],.000001)
   pieces=[ring] if len(ring)<=4 else [np.array(t.exterior.coords)[:3] for t in triangulate(g) if g.covers(t)]
   for q in pieces:
    xyz=np.c_[np.c_[q,np.ones(len(q))]@plane,q]
    for node in xyz:
     y,z=node[1:]
     if 107.-.0001<=z<=118.+.0001 and (abs(y-(G.deck(z)-.5))<.0001 or (min(abs(z-107),abs(z-118))<.0001 and y>=G.deck(z)-.5-.0001)):node[0]=rim_x(y,z)
    if len(xyz)==3:xyz=np.vstack((xyz,(xyz[0]+xyz[2])/2))
    o=copy.deepcopy(p);o.pop('instanceId',None);o['v']=G.native(xyz);o['zone']='rim_join';o['label']='Flush upper edge contact';out.append(o)
 return out
def hits_rim(p):
 return p['group']=='Hull above waterline' and any(Polygon(t[:,[1,2]]).intersection(rim_region).area>1e-7 for t in np.array(p['v'])[N.F[[6,7]]])
kept=[]
for p in retained:
 if p['instanceId'] not in frozen_ids and hits_rim(p):removed.add(p['instanceId']);new+=trim_rim(p)
 else:kept.append(p)
retained=kept;kept=[]
for p in new:
 if p.get('zone')!='rim_join' and hits_rim(p):kept+=trim_rim(p)
 else:kept.append(p)
new=kept
for a,b in zip(rz,rz[1:]):
 q=np.array([[rim_x(G.deck(b)-.1,b),G.deck(b)-.1,b],[rim_x(G.deck(b)-.5,b),G.deck(b)-.5,b],[rim_x(G.deck(a)-.5,a),G.deck(a)-.5,a],[rim_x(G.deck(a)-.1,a),G.deck(a)-.1,a]])
 G.add(new,G.native(q),'Flush planar forward outer edge','Hull above waterline',G.HULL,zone='flush_rim')

# Preserve every part outside the declared edit scope, including mod
# turrets, shafts, superstructure and the current resaved stern fields.
for p in list(new):
 if p.get('zone') not in ['fore_join','rim_join'] or np.ptp(p['v'][:,2])>=.03:continue
 poly=Polygon(p['v'][[0,2,6,4]][:,[1,2]]);options=[]
 for other in new+retained:
  if other is p:continue
  if p.get('zone')=='fore_join' and other.get('zone') not in ['fore_join','fore_side']:continue
  if p.get('zone')=='rim_join' and (other['group']!='Hull above waterline' or other.get('stern_frozen')):continue
  q=Polygon(other['v'][[0,2,6,4]][:,[1,2]])
  if poly.distance(q)>.0002:continue
  hull=poly.union(q).convex_hull.simplify(.00001,preserve_topology=True)
  if hull.area-poly.union(q).area>.0002:continue
  ring=np.array(hull.exterior.coords)[:-1]
  if len(ring)<=4:options.append((hull.area,other,ring))
 if options:
  _,other,ring=min(options,key=lambda x:x[0]);xyz=np.c_[[fore_x(y,z) for y,z in ring],ring]
  if any(item is other for item in retained):
   retained=[item for item in retained if item is not other];removed.add(other['instanceId']);other=copy.deepcopy(other);other.pop('instanceId',None);other['zone']='rim_join';new.append(other)
  if p.get('zone')=='rim_join':
   for node in xyz:
    y,z=node[1:]
    if 107.-.0001<=z<=118.+.0001 and abs(y-(G.deck(z)-.5))<.0001:node[0]=rim_x(y,z)
  if len(xyz)==3:xyz=np.vstack((xyz,(xyz[0]+xyz[2])/2))
  other['v']=G.native(xyz);other['merged_small_transition']=True;new=[item for item in new if item is not p]
preserved_ids=set(current)-removed
assert frozen_ids<=preserved_ids
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in removed:ship.remove(e)
nextid=max(current)+1;bygroup=collections.defaultdict(list);newmeta=[]
for p in new:
 p=copy.deepcopy(p);v=np.round(np.array(p['v']),5)
 if N.volume(v)<1e-7:continue
 c=np.round(v.mean(0)*32)/32;local=(v-c).astype(np.float32);fmt=lambda x:format(float(np.float32(x)),'.9g')
 e=E.Element('part',id='701',instanceId=str(nextid));E.SubElement(e,'vertexData',**{pre+axis:fmt(local[j,k]) for j,pre in enumerate(N.PRE) for k,axis in enumerate('xyz')},sym='None');E.SubElement(e,'position',**{a:fmt(c[k]) for k,a in enumerate('xyz')});E.SubElement(e,'rotation',x='0',y='0',z='0');E.SubElement(e,'scale',x='1',y='1',z='1');E.SubElement(e,'color',hex=p['color'],gloss='0',**({'deckType':'Wooden'} if p.get('deckType')=='Wooden' else {}));E.SubElement(e,'armor',value='32');ship.insert(list(ship).index(ship.find('partGroups')),e)
 p.update(instanceId=nextid,v=N.read701(e).tolist(),new_in_v6=True);newmeta.append(p);bygroup[p['group']].append(nextid);nextid+=1
pg=ship.find('partGroups')
for g in list(pg):
 ids=[int(x) for x in g.get('ids','').split(',') if x and int(x) not in removed];ids+=bygroup.pop(g.get('name'),[])
 if not ids:pg.remove(g);continue
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) not in ids:g.set('primary',str(ids[0]))
assert not bygroup
P=retained+newmeta
for p in P:p['v']=np.array(p['v']).tolist()
ship.set('description','Petropavlovsk V6 | merged tiny yellow sections | denser upper side panels | orthogonal fair underwater hull | sharp smooth tip | approved stern preserved');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(P,ensure_ascii=False),'utf8');audit=json.loads((D/'input_audit.json').read_text('utf8'))
report=dict(parts=len(ship.findall('part')),input_parts=len(current),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),input_sha256=audit['input_sha256'],removed_ids=sorted(removed),preserved_ids=sorted(preserved_ids),approved_stern_ids=sorted(frozen_ids),yellow_marked_ids=[p['id'] for p in audit['yellow']],new_parts=len(newmeta),underwater_before=len(underold),underwater_after=sum(p.get('zone')=='under_grid' for p in P),upper_side_before=239,upper_side_after=len(patch),tip_parts=sum(p.get('zone')=='tip_loft' for p in P),tip_deck_parts=sum(p.get('zone')=='tip_deck' for p in P),anchor_parts=sum(p.get('zone')=='anchor_simple' for p in P),anchor_central_parts=sum(p.get('anchor_center',False) for p in P),waterline_bands=G.BANDS.tolist(),waterline_colors=G.PAL,game_runtime_test=False)
assert report['parts']<=3000 and set(report['yellow_marked_ids'])<=removed
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');(D/'smoothing_report.json').write_text(json.dumps(proof,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if not k.endswith('_ids')},ensure_ascii=False,indent=2))
