from pathlib import Path
import copy,itertools,xml.etree.ElementTree as ET,sys,json,hashlib
import numpy as np
from shapely.geometry import Polygon,LineString,MultiPoint,Point
import math
sys.path.insert(0,'C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts')
import native_geometry as ng
HERE=Path(__file__).parent; base=next(HERE.glob('Sch*.na')); t=ET.parse(base);ship=t.find('ship'); parts={int(p.get('instanceId')):p for p in ship.findall('part')}; groups=ship.find('partGroups'); upper=next(g for g in groups if g.get('name')=='上层建筑'); uid=[]; count=43000; rm=[]; desc={}; seams=[]; cap_poly={}; cap_cells=[]; lamps=[]
stock=np.load(HERE/'stock.npz');src=np.load('work/schlieffen_v17_upper/reference.npz');reference=ET.parse(next(HERE.glob('* (1).na')));refs={int(p.get('instanceId')):p for p in reference.findall('./ship/part')}
# Each axis permutation preserves the six native faces of the solid.
perm=[]
for axes in itertools.permutations(range(3)):
 for flips in itertools.product([0,1],repeat=3):
  perm.append([sum((((k>>i)&1)^flips[i])<<axes[i] for i in range(3)) for k in range(8)])
def add(p,kind):
 global count
 p.set('instanceId',str(count));ship.insert(len(ship)-1,p);uid.append(count);desc[count]=kind;count+=1;return uid[-1]
def hexa(v,color,kind):
 v=np.round(np.array(v),5);candidates=[]
 for pm in perm:
  w=v[pm];d=w[:4].mean(0)[2]-w[4:].mean(0)[2]
  if d<=.000001: continue
  normals=np.cross(w[ng.F[:2,1]]-w[ng.F[:2,0]],w[ng.F[:2,2]]-w[ng.F[:2,0]])
  if min(normals[:,2])<=1e-8 or ng.volume(w,ng.F)<=1e-9:continue
  candidates.append((min(normals[:,2]/np.linalg.norm(normals,axis=1)),d,pm))
 if not candidates:raise ValueError((kind,v))
 pm=max(candidates)[2];return add(ng.make_vertex_hull(count,v[pm],color=color,armor=0),kind)
def rod(a,b,r,kind,col='343A3C'):
 return add(ng.make_round_hull(count,a,r,b,r,color=col,armor=0,physics=False),kind)
def nodes(loop,y):return np.round(np.c_[loop[:,0],np.zeros(len(loop))+y,loop[:,1]],5)
def loop_edges(out0,in0,out1,in1,y0,y1,kind,color):
 a,b,c,d=nodes(out0,y0),nodes(in0,y0),nodes(out1,y1),nodes(in1,y1); ids=[]
 for j in range(len(a)):
  k=(j+1)%len(a); ids.append(hexa([a[j],b[j],c[j],d[j],a[k],b[k],c[k],d[k]],color,kind))
 for j in range(len(a)):seams.append((ids[j-1],ids[j],np.array([a[j],b[j],c[j],d[j]]).tolist()))
 return ids
def reduce_loop(a,center,r=.06):
 d=a-center;return np.array(center)+d*((np.linalg.norm(d,axis=1)-r)/np.linalg.norm(d,axis=1))[:,None]
def outer_body(start):
 ps=[ng.mesh(parts[i])[0] for i in range(start,start+9)]
 def rim(low):
  p= [ps[0][4 if low else 6],*[v[0 if low else 2] for v in ps]];
  return np.array([*[a[[0,2]] for a in p],*[[ -a[0],a[2]] for a in p[::-1]]])
 lo=ps[0][0,1];hi=ps[0][2,1];return rim(True),rim(False),lo,hi
def bbox_stock(p):
 a=stock[p.get('id')].reshape(-1,3);sc=np.array([float(p.find('scale').get(k)) for k in 'xyz']);v=(a*sc)@ng.rotation(p.find('rotation')).T+[float(p.find('position').get(k)) for k in 'xyz'];return v
def copy_fit(i,x,y,z,scale_xyz=None):
 p=copy.deepcopy(refs[i]);p.find('position').attrib={k:ng.fmt(v) for k,v in zip('xyz',(x,y,z))};p.find('color').set('hex','6B777B');p.set('ignorePhysics','true');
 if scale_xyz is not None:p.find('scale').attrib={k:ng.fmt(v) for k,v in zip('xyz',scale_xyz)}
 return p
def stockpart(typ,pos,ang,scale,kind,color):
 e=ET.Element('part',id=str(typ),ignorePhysics='true');
 for name,vals in [('position',pos),('rotation',ang),('scale',scale)]:ET.SubElement(e,name,**{k:ng.fmt(q) for k,q in zip('xyz',vals)})
 ET.SubElement(e,'color',hex=color,gloss='0');ET.SubElement(e,'armor',value='0');return add(e,kind)
def native_rib(outline,y,kind,color):
 radius=float(np.max(abs(outline[:,0]))); z0=outline[:,1].min()+radius;z1=outline[:,1].max()-radius
 span=z1-z0; refz=(z1+z0)*.5; sradius=radius/2.35; rib_radius=2.48*sradius
 for ang,zc in [(0,z1),(180,z0)]:stockpart(1530,(0,y,zc),(0,ang,0),(sradius,1,sradius),kind,color)
 for side in [-1,1]:stockpart(1515,(side*radius,y,refz),(0,90*side,0),(span/5,1,(rib_radius-radius)/.15),kind,color)
def radius_at(out,z):
 return out.intersection(LineString([(-8,z),(8,z)])).bounds[2]
v22=ET.parse('C:/Users/11596/Downloads/Schlieffen-V22.na');v22parts={int(p.get('instanceId')):p for p in v22.findall('./ship/part')};pipe_profile={};pipeinfo=[]
for label,start,zlamp,lens,cap_src,bulk in [('fore',9474,16.2405,5.335,45,[(9.160,9.212),(11.223,11.274),(13.310,13.359),(15.392,15.441)]),('aft',9520,-13.3155,5.3665,28,[(-13.113,-13.064),(-10.323,-10.273),(-7.552,-7.503)])]:
 lower,upperrim,lo,hi=outer_body(start); cz=(lower[:,1].min()+lower[:,1].max())/2; center=np.array([0,cz]); deep=reduce_loop(lower,center,.13);tip=reduce_loop(upperrim,center,.13);
 loop_edges(lower,deep,upperrim,tip,lo,hi,label+' body walls','6B777B');
 for old in range(start,start+9):rm.append(old);ship.remove(parts[old]);
 def body(y):return lower+(upperrim-lower)*((y-lo)/(hi-lo))
 # Horizontal ribs seat on the outside skin. Shape adapts to the narrowing trunk.
 for y in [15.28,19.96,21.52]:native_rib(body(y),y,label+' lower external rib','59666B')
 uppermeshes=[ng.mesh(parts[i]) for i in range(start+27,start+45)]; upperpieces=[v for v,f in uppermeshes]; cap_outer=np.array(MultiPoint(np.concatenate([p[p[:,1]>25.584][:,[0,2]] for p in upperpieces])).convex_hull.exterior.coords)[:-1];cap_inner=reduce_loop(cap_outer,center,.078);region=Polygon(cap_inner);cap_poly[label]=cap_inner.tolist()
 # Source upper collar is higher than the narrowing shoulder. Build external ring on the dark upper wall.
 y=25.03;corner=np.array([0.,cz]);cut=[]
 for meshv,meshf in uppermeshes:
  for tri in meshf:
   pts=meshv[tri];hits=[]
   for u,v in ((0,1),(1,2),(2,0)):
    a0,b0=pts[u],pts[v]
    if (a0[1]-y)*(b0[1]-y)<0:hits.append(a0[[0,2]]+(y-a0[1])/(b0[1]-a0[1])*(b0[[0,2]]-a0[[0,2]]))
    elif abs(a0[1]-y)<1e-8:hits.append(a0[[0,2]])
   if len(hits)>=2:cut.extend(hits[:2])
 rib_outer=np.array(MultiPoint(cut).convex_hull.exterior.coords)[:-1];w0=rib_outer.copy();w1=rib_outer.copy()
 native_rib(w0,y,label+' upper external rib','424A4D')
 # This ledge follows the actual OBJ horizontal elevation. Its inward rim meets the original tapered cap base.
 pipekey=42 if label=='fore' else 26; raw=src[next(k for k in src if k.endswith('__'+str(pipekey)))];top=23.038
 plane=raw[(abs(raw[:,:,1]-top)<.003).all(1)&(abs(raw[:,:,0]).max(1)<4)&(abs(raw[:,:,2]-cz).max(1)<6)];platform=np.asarray(MultiPoint(plane[:,:,[0,2]].reshape(-1,2)).convex_hull.exterior.coords)[:-1]; assert len(platform)>=20
 shoulders=[ng.mesh(parts[j])[0] for j in range(start+9,start+27)];lo_sh=22.625;hi_sh=23.205
 def fx(y):
  p=[]
  for q in shoulders:
   for j in [0,2,4,6]:p.append(q[j,[0,2]]+(q[j+1,[0,2]]-q[j,[0,2]])*((y-lo_sh)/(hi_sh-lo_sh)))
  hull=MultiPoint(p).convex_hull; inn=[]
  for pt in platform:
   line=LineString([center,center+(pt-center)*1.8]);h=hull.boundary.intersection(line);inn.append(h.coords[0]);
  return np.array(inn)
 loop_edges(platform,fx(top-.032),platform,fx(top),top-.032,top,label+' vent shelf','68747A');pipe_profile[label]=Polygon(platform)
 pts=raw.reshape(-1,3); ids=range(12868,12888) if label=='fore' else range(13064,13078)
 pipegeom=np.load(HERE/'stock1148.npy').reshape(-1,3)
 for source_id in ids:
  srcp=v22parts[source_id].find('position');hint=np.array([float(srcp.get(k)) for k in 'xz']);picked=pts[(abs(pts[:,1]-23.682)<.01)&(np.linalg.norm(pts[:,[0,2]]-hint,axis=1)<.30)]
  ring=np.unique(picked[:,[0,2]].round(4),axis=0);assert len(ring)==20;ctr=(ring.min(0)+ring.max(0))/2;axes=np.linalg.eigh(np.cov((ring-ctr).T))[1];major=axes[:,1];theta=math.degrees(math.atan2(major[0],major[1]));small,large=2*np.max(abs((ring-ctr)@axes),axis=0)
  scale=np.array([small,23.682-top,large]);nid=stockpart(1148,(ctr[0],(23.682+top)/2,ctr[1]),(0,theta,0),scale,label+' hollow vent','828C8E');pipeinfo.append([nid,label,ctr.tolist()]);
  rot=np.array([[math.cos(math.radians(theta)),math.sin(math.radians(theta))],[-math.sin(math.radians(theta)),math.cos(math.radians(theta))]])
  points=pipegeom[:,[0,2]]*scale[[0,2]]@rot.T+ctr;assert pipe_profile[label].buffer(.001).covers(MultiPoint(points))
 def width(z):
  sl=region.intersection(LineString([(-5,z),(5,z)]));return (sl.bounds[2]+.012)
 # Segment the one longitudinal baffle at every transverse baffle; shared planes are internal.
 low,high=23.061,25.578;z0=region.bounds[1]+.03;z1=region.bounds[3]-.03
 def straightbox(xl,xr,zlo,zhi,y0,y1,name,color='34383B'):
  return hexa([[x,y,z] for z in (zlo,zhi) for y in (y0,y1) for x in (xl,xr)],color,name)
 last=z0
 for za,zb in bulk:
  straightbox(-.028,.028,last,za,low,high,label+' longitudinal baffle');
  hexa([[s*width(z),y,z] for z in (za,zb) for y in (low,high) for s in (-1,1)],'34383B',label+' transverse baffle');last=zb
 straightbox(-.028,.028,last,z1,low,high,label+' longitudinal baffle');
 # Actual OBJ cap endpoints: fourteen spoke seats, seven triangular-rod longitudinal ties.
 key=next(k for k in src if k.endswith('__'+str(cap_src)));ts=src[key]; verts=np.unique(ts[(ts[:,:,1].min(1)>25.54)&(abs(ts[:,:,2]-cz).max(1)<6)&(abs(ts[:,:,0]).max(1)<3.4)].reshape(-1,3),axis=0);floorpts=verts[abs(verts[:,1]-25.578)<.0015][:,[0,2]];clusters=[]
 for pt in floorpts:
  group=next((g for g in clusters if np.linalg.norm(np.mean(g,axis=0)-pt)<.085),None)
  if group is None:clusters.append([pt])
  else:group.append(pt)
 bases=np.array([np.mean(g,axis=0) for g in clusters]);assert len(bases)==14;zs=np.sort(bases[abs(bases[:,0])>2.54,1]);zs=sorted([z for z in zs if abs(z-cz)<.7]);back,front=min(zs),max(zs)
 for x,z in bases:
  endz=back if z<cz else front;rel=np.array([x,z-endz]);norm=np.linalg.norm(rel);end=np.array([0.,endz]); path=[]
  # Match source arch elevations and plan coordinates at four change-of-slope sections.
  for frac,h in [(0,26.522),(.245,26.467),(.50,26.32),(.75,26.05),(1.,25.577)]:
   q=end+rel*frac;path.append(np.array([q[0],h,q[1]]));
  for a,b in zip(path,path[1:]):rod(a,b,.030,label+' cap arch')
 for x in [-1.92,-1.28,-.64,0.,.64,1.28,1.92]:
  fraction=abs(x)/2.56;h=float(np.interp(fraction,[0,.245,.5,.75,1],[26.522,26.467,26.32,26.05,25.577]));rod([x,h,back],[x,h,front],.026,label+' cap cross-tie')
 # The four published foundations have a continuous as-built top at y=18.334.
 for side in (-1,1):
  source=979 if side==1 else 874;p=copy_fit(source,side*(lens-.8422),18.334+2.2565,zlamp);pp=add(p,label+' searchlight');lamps.append((pp,zlamp,side,label));
  # Source shell shape and bearings are the ones used on the learning save. The existing foundation supplies its upper walking surface.
  xbase=(4.125 if label=='fore' else 4.155);ro=1.78; deck=18.334;
  for sr,px,yy,sc,k in [(958 if side==1 else 942,xbase,deck-.185,(ro,ro,ro),'lower spherical shell'),(962 if side==1 else 944,xbase,deck,(2*ro/3,.77,2*ro/3),'outer coaming'),(963 if side==1 else 943,xbase-1.0,deck-.185,(2*ro/3,1.0,2*ro/3),'underside return'),(949 if side==1 else 978,xbase-.74,deck+1.65,(ro*2,1.36,ro*2),'inboard hood')]:
   add(copy_fit(sr,side*px,yy,zlamp,sc),label+' '+k)
  for off in [-1,1]:
   # Slim boxed side cheeks link the cowl to the foundation and funnel skin.
   ze=zlamp+off*ro*.98;foot=width(max(region.bounds[1]+.1,min(region.bounds[3]-.1,ze))) # obtain reference slope from actual trunk at either end
   prof=Polygon(body(deck));line=prof.intersection(LineString([(-8,ze),(8,ze)]));inboard=(line.bounds[2]-.015 if not line.is_empty else .5); x0,x1=sorted((side*inboard,side*(xbase-.72)));
   if x1-x0>.03:straightbox(x0,x1,ze-.04,ze+.04,deck,deck+1.654,label+' housing side cheek','6B777B')
   x0,x1=sorted((side*(xbase-.74),side*xbase));straightbox(x0,x1,ze-.04,ze+.04,deck,deck+.77,label+' housing lip cheek','6B777B')
  for za,zb in zip([z0]+[p[1] for p in bulk],[p[0] for p in bulk]+[z1]):cap_cells.append((label,side*min(1.0,.45*width((za+zb)/2)),(za+zb)/2))
orig=[int(i) for i in upper.get('ids').split(',') if i];upper.set('ids',','.join(map(str,[i for i in orig if i not in rm]+uid)));
ET.indent(t,space='  ');out=HERE/'funnels_candidate.na';out.write_bytes(ET.tostring(t.getroot(),encoding='utf-8')+bytes([10]));
manifest=dict(added=uid,removed=rm,types=desc,seams=seams,lamps=lamps,cells=cap_cells,sha256=hashlib.sha256(out.read_bytes()).hexdigest());(HERE/'geometry.json').write_text(json.dumps(manifest,ensure_ascii=False),encoding='utf-8');print(out,len(uid),len(rm),len(uid)-len(rm));
