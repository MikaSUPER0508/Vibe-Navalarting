from probe import *
from shapely.geometry import MultiPoint,box
from shapely.geometry.polygon import orient
from itertools import permutations
from copy import deepcopy
from math import atan2,degrees
root=ET.parse(NA);ship=root.find('ship'); old=parts(ship);new=parts(tree(pathlib.Path.home()/'Downloads/Schlieffen-V22.na')); grp=ship.find('partGroups'); upper=grp.findall('group')[-1]; orig=set(map(int,upper.get('ids').split(',')));uid=30000; generated={};removed=set();memo={}
def put(p,role):
 global uid
 p.set('instanceId',str(uid));ship.insert(len(ship)-1,p);generated[uid]=role;uid+=1;return p

def drop(i):
 if i not in removed and i in old:ship.remove(old[i]);removed.add(i)

def fmt(q):return str(ng.fmt(q,5))
def change_pos(p,pos):p.find('position').attrib.update({a:fmt(x) for a,x in zip('xyz',pos)})
def replace(i,p):ship.insert(list(ship).index(old[i]),p);ship.remove(old[i]);old[i]=p

def prism(points,low,hi,color,role,physics=True):
 # Test cyclic edges as the front end. The rear edge runs parallel when possible.
 ring=np.array(points,float);assert ring.shape==(4,2)
 sort=[]
 for j in range(4):
  p,q,r,s=np.roll(ring,-j,axis=0); normal=(q-p)[0]
  # direct q/p ordering according to volume; actual front face must have positive projected area.
  vec=[[t[0],y,t[1]] for u,w in ((p,q),(s,r)) for y in (low,hi) for t in (u,w)];vec=np.array(vec)
  if ng.volume(vec,ng.F)<0:vec=vec[[1,0,3,2,5,4,7,6]]
  dist=vec[:4,2].mean()-vec[4:,2].mean();n=np.cross(vec[1]-vec[0],vec[2]-vec[0]);
  if dist>1e-7 and n[2]>1e-8 and ng.volume(vec,ng.F)>1e-8:sort.append((n[2]/np.linalg.norm(n),dist,vec))
 assert sort,(ring,role);vec=max(sort,key=lambda k:(k[0],k[1]))[2];return put(ng.make_vertex_hull(uid,vec,color,armor=0,physics=physics),role)

def stock(pid,pos,rot,scale,colour,role):
 p=ET.Element('part',id=str(pid),ignorePhysics='true');
 for n,data in [('position',pos),('rotation',rot),('scale',scale)]:ET.SubElement(p,n,**{a:fmt(x) for a,x in zip('xyz',data)})
 ET.SubElement(p,'color',hex=colour,gloss='0');ET.SubElement(p,'armor',value='0');return put(p,role)

def beam(a,b,ra,role):return put(ng.make_round_hull(uid,a,ra,b,ra,'626E73',armor=0),role)
# Use geometrically matched pieces of the V22 iteration as fitted subassemblies.
base_remove={i for i,p in old.items() if i not in new and i in orig and xyz(p,'position')[2]>19}
for i in base_remove:drop(i)
# Replace the 3 discrete bands by a structural plate with real side access. Keep opening at 12.778.
for i in range(12602,12697):
 if 12641<=i<=12646 or 12647<=i<=12660 or 12679<=i<=12683:continue
 p=deepcopy(new[i]);put(p,'V22按OBJ同区接合');memo[i]=p
# Thin the bulwark's top flare, including center/mirror seams, along its own section.
for i in range(12638,12641):
 p=memo[i];vv=v(p);yy=vv[:,1];floor=yy.min();vv[:,1]=floor+(yy-floor)*.56;rep=ng.make_vertex_hull(int(p.get('instanceId')),vv,'6B777B',armor=5);k=list(ship).index(p);ship.remove(p);ship.insert(k,rep);memo[i]=rep
# Retire the full-width false window backing/repeated pillars across the front of V21's command room.
for i in range(12137,12236):drop(i)
# A single sequence of port-to-starboard solid sections. The convex projecting room ends under its own upper platform.
stations=[(28.945,2.34925),(28.9785,2.37939),(29.670,3.0015),(31.695,3.0015),(31.905,2.250),(32.039,1.500),(32.148,.750),(32.170,.110)]
for (z,w),(z2,w2) in zip(stations,stations[1:]):prism([[-w,z],[w,z],[w2,z2],[-w2,z2]],23.622,24.573,'6B777B','前伸指挥舱实体')
# Square framed panes are fitted to the vertical outward faces; pane pitch is taken from the glazing cut lines at y24.1.
coords=[(3.0015,29.670),(3.0015,31.695),(2.25,31.905),(1.5,32.039),(.75,32.148),(.11,32.17)]
for side in (-1,1):
 for j,(a,b) in enumerate(zip(coords,coords[1:])):
  a=np.array(a)*[side,1];b=np.array(b)*[side,1];delta=b-a;length=np.linalg.norm(delta);normal=np.array([side*delta[1],-side*delta[0]])/length
  count=2 if j==0 else 1
  for t in range(count):
   pos=a+delta*(t+.5)/count; rot=degrees(atan2(-normal[0],-normal[1]));pos+=normal*.011
   stock(954,[pos[0],24.065,pos[1]],[0,rot,0],[min(1.14,length/count*.82/.7544),.77,.59],'48545A','指挥舱贴窗')
# Half-round projected platform receives a central German searchlight at the OBJ gm850 extent.
sample=parts(tree(STUDY[0]));p=deepcopy(sample[3289]);change_pos(p,[0,24.778+2.25654,31.35]);put(p,'半圆前伸平台探照灯')
# Replace falsely solid inclined walls by the open longitudinal braces visible under the long gallery on either side.
for side in (-1,1):
 x=side*6.62; xi=side*5.49; zz=[33.10,34.68,36.69,38.25];
 for i,z in enumerate(zz):
  beam([x,15.195,z],[x,16.67,z],.056,'钢架立柱');beam([x,16.67,z],[xi,16.67,z],.052,'钢架顶横梁')
 for a,b in zip(zz,zz[1:]):
  beam([x,16.67,a],[x,16.67,b],.065,'钢架顶纵梁');beam([xi,16.67,a],[xi,16.67,b],.058,'钢架内顶纵梁');beam([x,15.19,a],[x,16.67,b],.046,'钢架外斜撑');beam([xi,16.67,a],[x,15.195,a],.052,'钢架横斜撑')
# Reuse former 792 fittings and fit their actual local origin/height to the two stored ladder openings.
for i in (12533,12542):
 p=deepcopy(old[i]);pos=xyz(p,'position');pos[1]=10.378;change_pos(p,pos);p.find('scale').set('y','1.2');replace(i,p)

def footprint(p):
 return MultiPoint(v(p)[:,[0,2]]).convex_hull
# Split exposed deck solids at their walking surface. Top 26 mm carries the finish and preserves the entire original footprint.
levels=[10.378,12.778,15.178,19.978,20.728,22.378,23.406,24.778,27.778]; level_counts=collections.Counter()
for p in list(ship.findall('part')):
 if p.get('id')!='701':continue
 i=int(p.get('instanceId'));vv=v(p);lo,hi=vv[:,1].min(),vv[:,1].max();z=vv[:,2].mean();
 if not 18<z<53 or hi-lo>.27 or hi-lo<.1 or p.find('color').get('hex') not in ('707B7F','6B777B'):continue
 if min(abs(hi-y) for y in levels)>.045:continue
 if np.sum(abs(vv[:,1]-hi)<.001)!=4 or np.sum(abs(vv[:,1]-lo)<.001)!=4:continue
 if abs(np.cross(vv[1]-vv[0],vv[2]-vv[0])[2])<1.e-7 or np.ptp(vv[:,0])<.18:continue
 # Exclude rail-foot trims and small outer lips. Its duplicate is a structural deck layer and fits precisely within the existing outer face.
 if footprint(p).area<.14:continue
 # Split between paired top/bottom coordinates to preserve sloped sidewalls.
 lower=vv.copy();top=vv.copy(); up=np.flatnonzero(np.isclose(vv[:,1],hi));low=np.flatnonzero(np.isclose(vv[:,1],lo));pairs=[]
 for h in up:
  b=min(low,key=lambda j:np.linalg.norm(vv[j,[0,2]]-vv[h,[0,2]]));pairs.append((h,b));
 if len(set(b for h,b in pairs))!=4:continue
 for h,b in pairs:
  mid=vv[h]+(vv[b]-vv[h])*.026/(hi-lo);lower[h]=mid;top[b]=mid
 try:lowpart=ng.make_vertex_hull(i,lower,p.find('color').get('hex'),armor=int(p.find('armor').get('value','0')),physics=p.get('ignorePhysics')!='true');newtop=ng.make_vertex_hull(uid,top,'747D7D',armor=0,physics=False)
 except ValueError:continue
 p.find('vertexData').attrib=lowpart.find('vertexData').attrib;p.find('position').attrib=lowpart.find('position').attrib
 p.find('rotation').attrib=lowpart.find('rotation').attrib;p.find('scale').attrib=lowpart.find('scale').attrib
 put(newtop,'甲板齐面饰面');level_counts[round(hi,3)]+=1
# Resolve open/solid guard against the source at y=15.85 using actual wall length, spanning the aft wing curves.
for g in grp:
 ids=[k for k in map(int,g.get('ids').split(',')) if k not in removed];
 if g is upper:ids.extend(generated.keys())
 g.set('ids',','.join(map(str,ids)))
ET.indent(root,space='  ');data=ET.tostring(root.getroot(),encoding='utf-8').replace(bytes([10]),bytes([13,10]));(D/'candidate.na').write_bytes(data);print('PARTS',len(ship.findall('part')),'removed',len(removed),'added',len(generated),collections.Counter(generated.values()),level_counts)
(D/'roles.json').write_text(json.dumps(generated,ensure_ascii=False),encoding='utf8')

