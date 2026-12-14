from pathlib import Path
from collections import Counter
import copy,sys,json,hashlib,xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon, MultiPoint, LineString, box
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
from probe import D,ROOT,SRC,NA,ng,xyz,v,parts,tree,getsrc,regs
sys.path[:0]=[str(ROOT/'work'/p) for p in ('schlieffen_v10_fair_hull','schlieffen_v4','schlieffen_v6')]

sys.path.insert(0,str(D.parent));from orientation import forward_score,orient
root=ET.parse(NA);ship=root.find('ship');old=parts(ship);ref=parts(tree(Path.home()/'Downloads/Schlieffen-V22.na'))
add={};roles={};want={};stage={};n=30000;gray='6B777B';seams=[];deck_areas={}
remove=set(i for i in old.keys()-ref.keys() if 11949<=i<=12291 or 12488<=i<=12491 or 9826<=i<=9836 and xyz(old[i],'position')[2]>20)
remove.update(range(12112,12126));remove.update(range(12137,12236));remove.update(i for i in (12083,12084,12086,12087,12090,12091,12095,12096,12097,12098,12099,12100,12101) if i in old)
def register(p,role,expected=None):
 global n
 p.set('instanceId',str(n));add[n]=p;roles[n]=role
 if expected is not None:want[n]=np.array(expected)
 n+=1;return n-1
def slab(quad0,quad1,role,color=gray,wood=False,physics=True):
 a,b=np.asarray(quad0),np.asarray(quad1);raw=np.r_[a[[0,1,3,2]],b[[0,1,3,2]]];vv=raw[orient(raw)];p=ng.make_vertex_hull(n,vv,color,armor=0,gloss=0,physics=physics,decimals=6)
 if wood:p.find('color').set('deckType','Wooden')
 return register(p,role,vv)
def horizontal(q,lo,hi,role,**kw):
 q=np.asarray(q);return slab(np.c_[q[:,0],np.broadcast_to(lo,4),q[:,1]],np.c_[q[:,0],np.broadcast_to(hi,4),q[:,1]],role,**kw)
def rect(x0,x1,z0,z1,lo,hi,role,**kw):return horizontal([[x0,z0],[x1,z0],[x1,z1],[x0,z1]],lo,hi,role,**kw)
def wall(a,b,thick,lo,hi,role,**kw):
 a,b=np.asarray(a),np.asarray(b);edge=b-a;delta=np.array([-edge[1],edge[0]])*thick/(2*np.linalg.norm(edge));return horizontal([a+delta,b+delta,b-delta,a-delta],lo,hi,role,**kw)
def from_ref(i):
 p=copy.deepcopy(ref[i]);expect=None
 if p.get('id')=='701':
  u=v(p);z,d=forward_score(u)
  if z<=0 or d<=0:u=u[orient(u,keep_surface=True)];p=ng.make_vertex_hull(n,u,p.find('color').get('hex'),armor=0,decimals=6)
  expect=u
 stage[i]=register(p,'舰桥主体、折边、栏杆与双舷平台',expect)
for i in range(12602,12697):
 if 12641<=i<=12646:continue
 if i in (12638,12639,12640):
  raw=v(ref[i]);u=raw.copy();upper=np.nonzero(u[:,1]>16.3)[0]
  for j in upper:
   k=min((k for k in upper if k!=j),key=lambda k:np.linalg.norm(raw[j]-raw[k]));
   if abs(raw[j,0])+raw[j,2]>abs(raw[k,0])+raw[k,2]:u[j]+=.4*(raw[k]-raw[j]);
  baked=ng.make_vertex_hull(n,u[orient(u)],gray,armor=0,decimals=6);stage[i]=register(baked,'围板折边减薄',v(baked));continue
 from_ref(i)
glass=np.load(ROOT/'work/schlieffen_v17_upper/reference.npz')['gsb038_schlieffen_1944_midfront_254__44'];points=np.unique(glass.reshape(-1,3)[:,[0,2]],axis=0);outerline=sorted([tuple(q) for q in points if q[1]>31.67]);y0,y1=22.378,24.573
back=v(ref[12678])[:4][[0,1,3,2]];front=np.array([[-2.9835,y0,29.901],[2.9835,y0,29.901],[2.9835,y1,29.901],[-2.9835,y1,29.901]])
i0=slab(back,front,'指挥室后肩');seams.append((stage[12678],i0,back));i1=rect(-2.9835,2.9835,29.901,31.48,y0,y1,'指挥室侧墙主体');seams.append((i0,i1,front))
for (xa,za),(xb,zb) in zip(outerline,outerline[1:]):horizontal([[xa,31.48],[xb,31.48],[xb,zb],[xa,za]],y0,y1,'指挥室弧形正面');
facepath=[(-2.9835,29.901),*outerline,(2.9835,29.901)]
for a,b in zip(facepath,facepath[1:]):
 a,b=np.array(a),np.array(b);edge=b-a;unit=edge/np.linalg.norm(edge);n2=np.array([-unit[1],unit[0]]);divisions=2 if np.linalg.norm(edge)>1.6 else 1
 for j in range(divisions):
  start=a+edge*j/divisions+unit*.046;end=a+edge*(j+1)/divisions-unit*.046
  horizontal([start,end,end+n2*.012,start+n2*.012],23.627,24.519,'舷侧与弧形正面窗玻璃',color='39464D',physics=False)
for side in (1,-1):
 def q(x,z):return [side*x,z]
 def sidewall(a,b,lo,hi):return wall(q(*a),q(*b),.020,lo,hi,'开口格舱立壁')
 for lo,hi,h,seat in [(33.0795,34.6785,16.566,15.366),(34.6785,36.678,16.7985,15.5985),(36.678,38.2785,16.566,15.366)]:
  if lo<34:env=[[5.679,lo],[6.6465,lo],[6.6465,hi],[5.438,hi],[5.438,33.321],[5.508,33.150]]
  elif hi>38:env=[[5.438,lo],[6.6465,lo],[6.6465,hi],[5.679,hi],[5.508,38.206],[5.438,38.036]]
  else:env=[[5.438,lo],[6.6465,lo],[6.6465,hi],[5.438,hi]]
  outline=Polygon([q(*p) for p in env]);zs=sorted(set(k[1] for k in env));
  for za,zb in zip(zs,zs[1:]):
   def width(z):
    c=outline.intersection(LineString([(-15,z),(15,z)]));return [c.bounds[0],c.bounds[2]]
   xa,xb=width(za);xc,xd=width(zb);horizontal([[xa,za],[xb,za],[xd,zb],[xc,zb]],15.178,seat,'格舱底座')
  sidewall((6.6365,lo),(6.6365,hi),seat,h)
  for aa,bb in zip(env,env[1:]+env[:1]):
   if aa[0]>6.6 and bb[0]>6.6 or aa[0]==bb[0]==5.438:continue
   if abs(aa[1]-bb[1])<1e-6 and aa[1] in (34.6785,36.678) and h<16.6:continue
   sidewall(aa,bb,seat,h)
  opens=(34.017,34.617) if lo<34 else ((36.741,37.341) if hi>38 else (34.752,35.352));lower=33.321 if lo<34 else lo;upper=38.036 if hi>38 else hi
  sidewall((5.448,lower),(5.448,opens[0]),seat,h);sidewall((5.448,opens[1]),(5.448,upper),seat,h)
 rect(side*6.678,side*6.728,32.754,38.945,15.178,16.18,'侧通道内围板');rect(side*6.678,side*7.579,32.716,32.754,15.178,16.18,'通道挡风短边')

# The open truss beneath each narrow side catwalk comes from six disconnected source components.
# Round section braces meet the same nodes as the polygonal longitudinal spar and deck post.
for side in (1,-1):
 x=7.1055*side
 for (ya,za),(yb,zb),rad in [((15.134,32.765),(13.923,37.725),.086),((13.923,37.725),(13.101,39.055),.086),((12.759,39.0855),(15.16,39.0855),.1335),((14.724,34.776),(15.006,35.7705),.04425),((14.4585,35.7705),(15.006,35.7705),.04425),((14.478,35.7735),(15.0045,36.768),.04425),((14.2335,36.771),(15.006,36.771),.04425),((14.22,36.765),(13.9725,37.7715),.04425),((13.9725,37.7715),(15.006,37.7715),.04425),((13.9725,37.7715),(15.0375,38.8845),.04425)]:
  rod=ng.make_round_hull(n,[x,ya,za],rad,[x,yb,zb],rad,gray,armor=0,decimals=6);register(rod,'双舷步道开敞桁架与斜撑')
# Three primary cantilevers are independent of the gallery bulwarks above.
for side in (1,-1):
 for za,zb,xa,xb in [(25.6245,25.725,6.5115,6.555),(26.628,26.7285,6.555,6.5115),(27.6285,27.729,5.184,5.139)]:
  x0=side*2.7495;qa=np.array([[x0,21.663,za],[side*xa,22.206,za],[side*xa,22.2825,za],[x0,22.2825,za]]);qb=qa.copy();qb[1:3,0]=side*xb;qb[:,2]=zb;slab(qa,qb,'上层翼台外挑梁')
def extrude_cells(poly):
 if poly.geom_type!='Polygon':return [q for g in getattr(poly,'geoms',[]) for q in extrude_cells(g)]
 if poly.area<.001:return []
 c=np.array(poly.exterior.coords)[:-1];
 if len(c)==4 and not poly.interiors and abs(poly.convex_hull.area-poly.area)<1e-7:return [c]
 tris=[t for t in constrained_delaunay_triangles(poly).geoms if t.area>.002];out=[]
 while tris:
  a=tris.pop();joined=False
  for j,b in enumerate(tris):
   if not a.touches(b):continue
   comb=a.union(b)
   if comb.geom_type=='Polygon' and not comb.interiors and len(comb.exterior.coords)==5 and abs(comb.area-comb.convex_hull.area)<1e-8:
    out.append(np.array(comb.exterior.coords)[:-1]);tris.pop(j);joined=True;break
  if not joined:
   c=np.array(a.exterior.coords)[:3];mid=(c+np.roll(c,-1,axis=0))/2;ctr=c.mean(0);out.extend(np.array([c[j],mid[j],ctr,mid[j-1]]) for j in range(3))
 return out
def section(vv,f,y):
 tr=vv[f];aa=tr.reshape(-1,3);bb=np.roll(tr,-1,axis=1).reshape(-1,3);cut=(aa[:,1]<y)!=(bb[:,1]<y)
 if not np.any(cut):return None
 aa,bb=aa[cut],bb[cut];pts=aa+(bb-aa)*((y-aa[:,1])/(bb[:,1]-aa[:,1]))[:,None];return MultiPoint(pts[:,[0,2]]).convex_hull
active={**{i:p for i,p in old.items() if i not in remove},**add};meshdata={i:ng.mesh(p) for i,p in active.items() if p.get('id') in ('701','0') and 17<xyz(p,'position')[2]<67 and xyz(p,'position')[1]>6};src=getsrc();
# Cut every overlay to the existing tabletop, the source walking surface and the solids rising off it.
for y,source_y in [(10.378,10.38),(12.778,12.78),(15.178,15.18),(17.247,17.25),(19.978,19.98),(20.729,20.73),(22.378,22.28),(23.406,23.41),(24.778,24.78),(27.778,27.78)]:
 floors=[]; blockers=[]
 for i,(vv,f) in meshdata.items():
  low,high=vv[:,1].min(),vv[:,1].max()
  if low>y+.07 or high<y-.005:continue
  if abs(high-y)<.0045 and high-low>.018:
   face=vv[np.abs(vv[:,1]-high)<.00025][:,[0,2]]
   if len(face)>2:floors.append(MultiPoint(face).convex_hull)
  if low<y+.038 and high>y+.007:
   q=section(vv,f,max(low+.00015,min(high-.00015,y+.018)))
   if q is not None and q.area>1e-7:blockers.append(q)
 if not floors:continue
 support=unary_union(floors).buffer(.0003,join_style=2).buffer(-.0003,join_style=2)
 srcdeck=regs(src,source_y);clip=srcdeck.intersection(support).intersection(box(-15,18.35,15,53)); free=clip.difference(unary_union(blockers).buffer(.025,join_style=2)).buffer(-.055,join_style=2).simplify(.042,preserve_topology=True)
 # Leave a narrow gray perimeter strip, including the edges around stairs and upright faces.
 safe=free.intersection(support.buffer(-.012,join_style=2));polys=[p for p in getattr(safe,'geoms',[safe]) if p.area>.24]
 begin=len(add);area=0
 for p in polys:
  if p.geom_type!='Polygon':continue
  # Smooth tiny OBJ tessellation teeth before subdivision, always staying inside the supported outline.
  for quad in extrude_cells(p):
   try:id0=horizontal(quad,y,y+.028,'薄木甲板饰面',color='786A5D',wood=True,physics=False)
   except ValueError:continue
   area+=Polygon(quad).area
 deck_areas[y]={'area':round(area,3),'parts':len(add)-begin};print('deck',y,deck_areas[y],flush=True)

def write():
 members=ship.find('partGroups')
 for i in sorted(remove):
  if i in old:ship.remove(old[i])
 ix=list(ship).index(members)
 for p in add.values():ship.insert(ix,p);ix+=1
 for g in members:
  ii=[int(i) for i in g.get('ids','').split(',') if i];ii=[i for i in ii if i not in remove]
  if g.get('name')=='上层建筑':ii.extend(add)
  g.set('ids',','.join(map(str,ii)))
  if int(g.get('primary')) not in ii:g.set('primary',str(ii[0]))
 ET.indent(root,space='  ');root.write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
def validate():
 ps=parts(tree(D/'candidate.na'));stats=Counter(roles.values());maxerr=0;minvol=1e9;mindz=1e9;maxseam=0
 for i,p0 in add.items():
  p=ps[i];m=ng.mesh(p)
  if m is None:continue
  vv,f=m;vol=float(ng.volume(vv,f));assert vol>0,(i,vol);minvol=min(minvol,vol)
  if p.get('id')=='701':
   normal,d=forward_score(vv);assert normal>0 and d>0,(i,normal,d);mindz=min(mindz,d)
  if i in want:maxerr=max(maxerr,float(np.linalg.norm(vv-want[i],axis=1).max()))
  if '饰面' in roles[i] or '玻璃' in roles[i]:assert p.get('ignorePhysics')=='true',i
 for i,j,shared in seams:
  aa=v(ps[i]);bb=v(ps[j]);err=max(np.linalg.norm(aa[np.argmin(np.linalg.norm(aa-s,axis=1))]-bb[np.argmin(np.linalg.norm(bb-s,axis=1))]) for s in shared);maxseam=max(maxseam,err);assert err<.001,(i,j,err)
 report={'base':NA.name,'parts':len(ps),'add':len(add),'removed':len(remove),'delta':len(ps)-len(old),'new_ids':[min(add),max(add)],'categories':dict(stats),'max_roundtrip_m':maxerr,'min_701_abcd_forward_m':mindz,'min_native_volume':minvol,'shared_section_error_m':maxseam,'deck_areas_m2':deck_areas,'sha256':hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest()};(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(report,ensure_ascii=False))
write();validate()
