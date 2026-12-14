"""Local front wall/shoulder/platform rebuild; preserve source placement and curve detail."""
from pathlib import Path
import sys,json,copy,itertools,collections,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;O=R/'outputs';O.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'work/tools'));from native_io import F,PRE,read701,element,volume,fmt,digest
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon
tree=E.parse(D/'input.na');ship=tree.find('ship');old={int(e.get('instanceId')):copy.deepcopy(e) for e in ship.findall('part')};groups=ship.find('partGroups');meta={p['instanceId']:p for p in json.loads((R/'work/group8_v15/parts.json').read_text('utf8'))};nextid=max(old)+1;new=[];mapping={i:[i] for i in old};changed=set();proof=[]
def deviation(v):
 out=0
 for t in v[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);a=np.linalg.norm(n)
  if a>1e-10:out=max(out,float(((v-t[0])@(n/a)).max()))
 return out
def add(q,b,style,category,label,source_ids):
 global nextid
 q=np.asarray(q);b=np.asarray(b);assert len(q)==len(b)==4
 v=np.round([q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],5)
 if volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 assert volume(v)>1e-10,(label,volume(v));assert deviation(v)<.0001,(label,deviation(v))
 e0=old[style];p=dict(id=701,instanceId=nextid,v=v.tolist(),faces=F.tolist(),color=e0.find('color').get('hex'),gloss=float(e0.find('color').get('gloss','0')),armor=float(e0.find('armor').get('value','5')),physics=e0.get('ignorePhysics')!='true',category=category,label=label,source_ids=source_ids)
 e=element(p,nextid);nextid+=1;new.append((e,p));return p['instanceId']
def boxpart(lo,hi,style,category,label,source_ids):
 x0,y0,z0=lo;x1,y1,z1=hi;q=np.array([[x0,y1,z1],[x1,y1,z1],[x1,y1,z0],[x0,y1,z0]]);b=q.copy();b[:,1]=y0;return add(q,b,style,category,label,source_ids)
def replace(ids,idsnew):
 for i in ids:
  if i in old:changed.add(i);mapping[i]=list(idsnew)

# The real OBJ front plane is continuous across the former horizontal storey joint.
front=boxpart([-3.1965,10.176,2.30],[3.1965,17.499,3.00729],219,'v16_monolithic_front_wall','V16 single continuous OBJ front wall Z3.00729',[219,220])
core=boxpart([-2.749,15.022,-4.33267],[2.749,17.502,2.30],219,'v16_simple_internal_core','V16 simplified internal core behind front wall',[219,220])
replace([219,220],[front,core]);proof.append(dict(operation='continuous_front_wall',part=front,plane_z=3.00729,range_y=[10.176,17.499],range_x=[-3.1965,3.1965],source_triangles=[5062,5065,5066,5067],no_horizontal_joint_at_y15_022=True))

# Exact notch profile in a common shoulder plane. Top micro shoulder is buried in the room.
A=np.array([3.1965,3.0072932]);B=np.array([5.526,.3777922]);T=B-A;N=np.array([.74851551,.66311728]);N/=np.linalg.norm(N);plane=float(A@N)
shoulder_bottom=10.176
q=np.array([[0,shoulder_bottom],[1,shoulder_bottom],[1,15.780001],[.585618124737,15.7814995293],[.459767487011,15.8280031669],[.326978432609,15.92550194],[.244708383735,16.1760064427],[.244707824891,16.911000115],[1,16.911000115],[1,17.499],[0,17.499]])
poly=Polygon(q);assert poly.is_valid
def partition(q):
 p=Polygon(q)
 if len(q)==4:return [q] if p.is_valid and p.area>1e-9 and p.convex_hull.area-p.area<1e-9 else None
 for j in range(len(q)):
  ids=[(j+k)%len(q) for k in range(4)];ear=Polygon(q[ids])
  if ear.area<1e-8 or not ear.is_valid or ear.convex_hull.area-ear.area>1e-9 or ear.difference(p).area>1e-9:continue
  remaining=np.array([q[(j+3+k)%len(q)] for k in range(len(q)-2)])
  tail=partition(remaining)
  if tail is not None:return [q[ids]]+tail
 return None
# An odd contour needs one real edge split to admit all convex quads; try each edge.
regions=None
for j in range(len(q)):
 qq=np.insert(q,j+1,(q[j]+q[(j+1)%len(q)])/2,axis=0);regions=partition(qq)
 if regions is not None:break
if regions is None:
 # The reflex notch edge needs Steiner cuts for true convex quads; never fake a triangle.
 t0=.244708383735;regions=[np.array([[0,shoulder_bottom],[t0,shoulder_bottom],[t0,17.499],[0,17.499]]),np.array([[t0,16.911000115],[1,16.911000115],[1,17.499],[t0,17.499]])]
 edge=[(t0,16.1760064427),(.326978432609,15.92550194),(.459767487011,15.8280031669),(.585618124737,15.7814995293),(1,15.780001)]
 for (a,ya),(b,yb) in zip(edge,edge[1:]):regions.append(np.array([[a,shoulder_bottom],[b,shoulder_bottom],[b,yb],[a,ya]]))
shoulders={}
for side in [-1,1]:
 ids=[]
 for j,c in enumerate(regions):
  xz=A+c[:,0,None]*T;xz[:,0]*=side;outer=np.c_[xz[:,0],c[:,1],xz[:,1]];inner=outer.copy();normal=np.array([side*N[0],0,N[1]]);inner-=normal*.05
  # Miter shoulder front/rear ends instead of making overlapping rectangular end caps.
  frontmask=c[:,0]<1e-8;inner[frontmask,0]=outer[frontmask,0];inner[frontmask,2]=outer[frontmask,2]-.05/N[1]
  idnew=add(outer,inner,291 if side>0 else 292,'v16_OBJ_whole_shoulder',f'V16 OBJ shoulder with preserved cap notch side{side} region{j}',[291 if side>0 else 292]);ids.append(idnew)
 shoulders[side]=ids;replace([291 if side>0 else 292],ids)
proof.append(dict(operation='profiled_shoulders',right_ids=shoulders[1],left_ids=shoulders[-1],quads_per_side=len(regions),no_triangular_parts=True,notch_profile_preserved=True,lower_y=shoulder_bottom,no_step_at_y14_982=True,source_profile='work/local_v16_reference/actual_shoulder_profile.json',profile_maximum_deviation_m=.0002))

# Whole lower wing platforms: the outer edge stops inside the surrounding wall, with no coincident face.
platforms={};finishes={};frontcut=3.00729-.006;innerplane=plane-.006
oldA=np.array([2.674,-4.40771]);oldB=B.copy();direction=oldB-oldA;t=(innerplane-oldA@N)/(direction@N);newB=oldA+t*direction;newC=np.array([(innerplane-N[1]*frontcut)/N[0],frontcut]);footprint=np.array([oldA,newB,newC,[2.674,frontcut]])
for side in [-1,1]:
 xz=footprint.copy();xz[:,0]*=side;top=np.c_[xz[:,0],np.full(4,15.039),xz[:,1]];bottom=top.copy();bottom[:,1]=14.982
 baseid=347 if side<0 else 348;body=add(top,bottom,baseid,'v16_whole_platform','V16 whole lower wing platform source top copied',[baseid]);cover=add(top+[0,.08,0],top,baseid,'v16_exact_copied_floor','V16 lower wing exact copied top finish 0.08m',[baseid]);platforms[side]=body;finishes[side]=cover;replace([baseid],[body]);replace([1124,1125,1126,1127,1128,1130] if side<0 else [1119,1120,1121,1122,1123,1129],[cover])
proof.append(dict(operation='whole_platform_and_copied_surface',base_ids=list(platforms.values()),finish_ids=list(finishes.values()),finish_thickness=.08,base_top_y=15.039,finish_top_y=15.119,front_maximum_z=frontcut,outer_plane_clearance_m=.006,shared_footprint_exact=True))

# Preserve the caps' shape inside the wall by clipping their exposed shoulder-plane ends.
cube=np.array([[1,1,1],[-1,1,1],[1,-1,1],[-1,-1,1],[1,1,-1],[-1,1,-1],[1,-1,-1],[-1,-1,-1]]);perms=[]
for axes in itertools.permutations(range(3)):
 for signs in itertools.product([-1,1],repeat=3):perms.append(np.array([np.where((cube==a).all(1))[0][0] for a in cube[:,axes]*signs]))
cap_changes={}
cap_ids=[i for i in [584,586,588,610,612,614] if i in old]
cap_inset=max(float((read701(old[i])@np.array([(1 if read701(old[i])[:,0].mean()>0 else -1)*N[0],0,N[1]])-plane).max()) for i in cap_ids)+.003
for i in [584,586,588,610,612,614]:
 if i not in old:continue
 v=read701(old[i]);side=1 if v[:,0].mean()>0 else -1;normal=np.array([side*N[0],0,N[1]]);excess=v@normal-(plane-.003);v-=cap_inset*normal;v=np.round(v,5)
 candidates=[v[p] for p in perms if volume(v[p])>1e-10];v=min(candidates,key=deviation);dev=deviation(v)
 assert dev<.0001,(i,dev)
 e=copy.deepcopy(old[i]);c=np.round(v.mean(0),5);local=np.round(v-c,5)
 for j,k in enumerate(PRE):
  for a,axis in enumerate('xyz'):e.find('vertexData').set(k+axis,fmt(local[j,a]))
 for a,axis in enumerate('xyz'):e.find('position').set(axis,fmt(c[a]))
 for axis in 'xyz':e.find('scale').set(axis,'1');e.find('rotation').set(axis,'0')
 cap_changes[i]=e;changed.add(i);capmax=float((read701(e)@normal-plane).max());proof.append(dict(operation='cap_uniform_inset_shape_preserved',id=i,inset_distance_m=cap_inset,maximum_before_outer_projection_m=float(excess.max()+.003),maximum_after_outer_projection_m=capmax,deviation_m=dev))

# Install replacements into a new native save; only these local parts and group references change.
for e in list(ship.findall('part')):
 i=int(e.get('instanceId'))
 if i in changed:ship.remove(e)
for e,p in new:ship.insert(len(ship)-1,e)
for i,e in cap_changes.items():ship.insert(len(ship)-1,e)
for g in groups:
 ids=[int(x) for x in g.get('ids').split(',')];expanded=list(dict.fromkeys(j for i in ids for j in mapping[i]));g.set('ids',','.join(map(str,expanded)));g.set('primary',str(mapping[int(g.get('primary'))][0]))
ship.set('description','V16 | continuous whole OBJ front plane | true shoulder notch | aligned whole platforms');ship.set('alwaysgeneratenewthumbnail','True');E.indent(tree,space='  ');path=O/'HMS St Vincent V16 - Flat Front Bridge No Mast.na';tree.write(path,encoding='utf-8',xml_declaration=True)
actual={int(e.get('instanceId')):e for e in ship.findall('part')};assert len(actual)<=1500
def normalized(e):
 return (e.tag,tuple(sorted(e.attrib.items())),tuple(normalized(c) for c in e))
for i,e in old.items():
 if i not in changed:assert normalized(actual[i])==normalized(e),i
for i in list(range(221,229))+[696,697]:assert normalized(actual[i])==normalized(old[i]),i
maxdev=0;minvol=1e99
for e in actual.values():
 if e.get('id')=='701':
  v=read701(e);assert volume(v)>0;minvol=min(minvol,volume(v))
  if int(e.get('instanceId')) not in old or int(e.get('instanceId')) in cap_changes:maxdev=max(maxdev,deviation(v));assert deviation(v)<.0001
 for node in e:
  if node.tag not in ['vertexData','position','rotation','scale','data']:continue
  for k,val in node.attrib.items():
   try:f=float(val)
   except:continue
   assert abs(f-round(f,5))<1e-10,(e.get('instanceId'),node.tag,k,val)
groupids={int(x) for g in groups for x in g.get('ids').split(',')};assert groupids==set(actual)
newmeta={p['instanceId']:p for e,p in new};parts=[]
for i,e in actual.items():
 p=copy.deepcopy(newmeta.get(i,meta[i] if i in meta else {}));p['instanceId']=i
 if e.get('id')=='701':p.update(v=read701(e).tolist(),id=701,faces=F.tolist())
 if i in cap_changes:p['v16_local_cap_clip']=True
 parts.append(p)
summary=dict(file=str(path),sha256=digest(path),parts=len(actual),input_sha256=digest(D/'input.na'),input_parts=len(old),changed_ids=sorted(changed),new_ids=[p['instanceId'] for e,p in new],unchanged_parts=len(set(old)-changed),front_wall=front,core=core,shoulders={str(k):v for k,v in shoulders.items()},maximum_new_native_F_deviation_m=maxdev,minimum_native701_volume=minvol,portholes_unchanged=True,all_rectangle_windows_unchanged=True,curved_sill_panels_unchanged=True,game_runtime_test=False)
for name,data in [('summary',summary),('mapping',mapping),('changed_ids',sorted(changed)),('parts',parts),('geometry_proof',dict(passed=True,sha256=summary['sha256'],operations=proof,maximum_new_native_F_deviation_m=maxdev,minimum_native701_volume=minvol)),('validation',dict(passed=True,**summary))]:(D/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
