from v24_common import *
from shapely.geometry import Polygon,box
from copy import deepcopy
import hashlib
out=w/'stern';out.mkdir(exist_ok=True)
tree=ET.parse(w/'input_V23.na');ship=tree.find('ship');by={int(p.get('instanceId')):p for p in ship.findall('part')};groups={p.get('hotkey'):p for p in ship.findall('partGroups/group')};members={k:list(map(int,v.get('ids').split(','))) for k,v in groups.items()}; new=[];surfaces=[];decks=[];belts=[]
ref=primary_src();facets=ref[(ref[:,:,0].min(1)>2.8)&(ref[:,:,2].min(1)<-105.99)&(ref[:,:,2].max(1)>-125.51)&(ref[:,:,1].min(1)<5.579)&(ref[:,:,1].max(1)>1.52)]
ends=(-125.5,-106.);bottom=3.0795
side=[t for t in facets if t[:,1].max()>5.57 and 3.078<t[:,1].min()<3.081]; assert len(side)>4
polys=[Polygon(t[:,[2,1]]) for t in side]; widths=[]
for t in side:widths.append(np.linalg.solve(np.c_[t[:,2],t[:,1],np.ones(3)],t[:,0]))
white={i for i,p in by.items() if p.find('color').get('hex')=='FFFFFF'};assert len(white)==15
remove=white|{6336,6343,6344,6351}|set(range(5716,5728))|{6320,6321,6327,6328,6329,6335}|set(range(7465,7481)); geom={i:mesh(p)[0] for i,p in by.items() if i in remove}
edge={round(q[2],5):q[1] for i in (5716,5719,5722,5725) for q in geom[i][[2,6]]}; zs=sorted(edge);dy=lambda z:float(np.interp(z,zs,[edge[k] for k in zs]));top=Polygon([(ends[0],bottom),(ends[1],bottom)]+[(z,dy(z)) for z in zs[::-1]])
def add(v,template,key):
 v=np.array(v);i=66000+len(new);old=by[template];p=make_vertex_hull(i,v,color='6B777B',decimals=8);p.attrib=dict(old.attrib,instanceId=str(i));p.find('color').attrib=old.find('color').attrib.copy();p.find('armor').attrib=old.find('armor').attrib.copy();a,f=mesh(p);assert volume(a,f)>1e-8 and a[:4,2].mean()>a[4:,2].mean(),(i,v);ship.insert(list(ship).index(ship.find('partGroups')),p);members[key].append(i);new.append(i);return i
# Each upper node is obtained from an original OBJ planar facet. End interfaces use the existing adjoining cross-sections.
def project(z,y,c):
 x=np.dot(c,[z,y,1]);
 for ze,a,b,j in ((ends[0],6343,6351,4),(ends[1],6336,6344,0)):
  if abs(z-ze)<1e-7:
   l,m,h=geom[a][j],geom[a][j+2],geom[b][j+2];yy=np.interp(y,[bottom,dy(ze)],[l[1],h[1]]);x=np.interp(yy,[l[1],m[1],h[1]],[abs(l[0]),abs(m[0]),abs(h[0])]);y=yy
 return [x,y,z]
def sym(rows):return [[a*x,y,z] for x,y,z in rows for a in (-1,1)]
from shapely.geometry import LineString,Point
# Cut only on actual polygon vertices. Each resulting cross-section is quadrilateral or a triangular prism with a shared outer corner.
for p,c in zip(polys,widths):
 clipped=p.intersection(top)
 if clipped.area<1e-8:continue
 # Cuts at constant z give horizontal joint faces between the two full-beam prisms which meet at an OBJ diagonal.
 cuts=sorted(set(round(q[0],9) for q in clipped.exterior.coords) | {z for z in (-123.25,-109.) if clipped.bounds[0]+1e-7<z<clipped.bounds[2]-1e-7});
 for a,b in zip(cuts,cuts[1:]):
  if b-a<1e-6:continue
  xs=[]
  for z in (b,a):
   h=clipped.intersection(LineString([(z,1),(z,8)]));
   if h.is_empty:
    pts=np.array(clipped.exterior.coords); yy=pts[np.abs(pts[:,0]-z)<1e-7,1]; low,high=yy.min(),yy.max()
   else:low,high=h.bounds[1],h.bounds[3]
   xs.extend([project(z,low,c),project(z,high,c)])
  v=np.array(sym(xs));
  if min(np.linalg.norm(v[2]-v[0]),np.linalg.norm(v[6]-v[4]))>1e-6:
   surfaces.append(add(v,6336,'1'));continue
  # Divide the one triangular section into three convex four-sided sections.
  q=np.unique(np.array(xs).round(8),axis=0);assert len(q)==3
  center=q.mean(0);mid=(q+np.roll(q,-1,axis=0))/2
  for j in range(3):
   ring=np.array([q[j],mid[j],center,mid[j-1]]);possible=[]
   for cycle in (ring,ring[::-1]):
    for shift in range(4):
     a0,a1,a2,a3=np.roll(cycle,shift,axis=0);vv=np.asarray(sym([a0,a1,a3,a2]));norm=np.cross(vv[1]-vv[0],vv[2]-vv[0]);dz=vv[:4,2].mean()-vv[4:,2].mean()
     if norm[2]>1e-8 and dz>1e-8 and volume(vv,F)>1e-8:possible.append((norm[2]/np.linalg.norm(norm),vv))
   assert possible,(j,ring);surfaces.append(add(max(possible,key=lambda t:t[0])[1],6336,'1'))
# Matching wood and metal rim end exactly on the upper shell contour.
levels=sorted(set(zs)|{round(q[0],7) for p in polys if p.intersection(top).area>1e-8 for q in p.intersection(top).exterior.coords if abs(q[1]-dy(q[0]))<1e-6});
for a,b in zip(levels,levels[1:]):
 if b-a<1e-6:continue
 for j,tmpl,key in [(0,5717,'5'),(1,5718,'3'),(2,5716,'5')]:
  v=[]
  for z in (b,a):
   yy=dy(z);pt=Point(z,yy);k=np.argmin([p.distance(pt) for p in polys]);x=project(z,yy,widths[k])[0];span=[(-x,-x+.4),(-x+.4,x-.4),(x-.4,x)][j];v.extend([[xx,yy+h,z] for h in (0,.11) for xx in span]);
  decks.append(add(v,tmpl,key))
def width(z,y):
 a=facets[:,:,[2,1]];d0=a[:,1]-a[:,0];d1=a[:,2]-a[:,0];u=np.array([z,y])-a[:,0];det=d0[:,0]*d1[:,1]-d1[:,0]*d0[:,1];ok=abs(det)>1e-12;det=np.where(ok,det,1);l=(u[:,0]*d1[:,1]-u[:,1]*d1[:,0])/det;r=(d0[:,0]*u[:,1]-d0[:,1]*u[:,0])/det;ok&=(l>=-2e-7)&(r>=-2e-7)&(l+r<=1+2e-7);f=facets[ok];return max(f[:,0,0]+l[ok]*(f[:,1,0]-f[:,0,0])+r[ok]*(f[:,2,0]-f[:,0,0]))
old0={round(q[2],8):(abs(q[0]),q[1]) for i in [6320,6321,6327,*range(7465,7473)] for q in geom[i][[0,4]]};oldz=sorted(old0);stations=sorted(set(oldz)|{-110.736,-114.342,-115.3395,-119.9355})
def limits(z):
 low=[np.interp(z,oldz,[old0[k][j] for k in oldz]) for j in (0,1)];mid=[width(z,2.8125-1e-6),2.8125];upper=[width(z,bottom-1e-6),bottom];
 for ze,mt,tt,j in [(ends[0],6327,6335,7),(ends[1],6320,6328,3)]:
  if abs(z-ze)<1e-7:mid=list(geom[mt][j,:2]);upper=list(geom[tt][j,:2]);
 return [low,mid,upper]
for a,b in zip(stations,stations[1:]):
 for j in (0,1):belts.append(add(sym([[x,y,z] for z in (b,a) for x,y in limits(z)[j:j+2]]),6328,'1'))
# Split the long lower shell at the original upper-shell joint. Keep the original
# end sections, and make the new station share the upper-shell and belt vertices.
split_z=-124.14986975
live_parts={int(p.get('instanceId')):p for p in ship.findall('part')}
base_shell=mesh(live_parts[66010])[0]
upper_aft=mesh(live_parts[66015])[0]
upper_forward=mesh(live_parts[66014])[0]
belt=mesh(live_parts[66060])[0]
mid_section=[]
for index in range(4):
 fraction=(split_z-base_shell[index,2])/(base_shell[index+4,2]-base_shell[index,2])
 mid_section.append(base_shell[index]+fraction*(base_shell[index+4]-base_shell[index]))
mid_section=np.asarray(mid_section)
# Lower left/right edges meet the belt top. Upper left/right edges meet the
# adjoining shell pieces at their shared station.
for index,belt_index in ((0,2),(1,3)):
 fraction=(split_z-belt[belt_index,2])/(belt[belt_index+4,2]-belt[belt_index,2])
 mid_section[index]=belt[belt_index]+fraction*(belt[belt_index+4]-belt[belt_index])
mid_section[2]=upper_forward[0]
mid_section[3]=upper_forward[1]
assert np.allclose(upper_aft[4:6],upper_forward[:2],atol=1e-8)
assert not any(int(p.get('instanceId'))==66089 for p in ship.findall('part'))
def revised_shell(instance_id,source,vertices):
 generated=make_vertex_hull(instance_id,vertices,
     color=source.find('color').get('hex'),
     gloss=float(source.find('color').get('gloss','0')),
     armor=float(source.find('armor').get('value','0')),
     physics=source.get('ignorePhysics')!='true',decimals=8)
 result=deepcopy(source);result.set('instanceId',str(instance_id))
 for tag in ('vertexData','position','rotation','scale'):
  result.find(tag).attrib=generated.find(tag).attrib.copy()
 return result
shell_front=revised_shell(66010,live_parts[66010],np.vstack([base_shell[:4],mid_section]))
shell_aft=revised_shell(66089,live_parts[66010],np.vstack([mid_section,base_shell[4:]]))
shell_index=list(ship).index(live_parts[66010])
ship.remove(live_parts[66010])
ship.insert(shell_index,shell_front)
ship.insert(shell_index+1,shell_aft)
members['1'].append(66089)
new.append(66089)
for i in remove:ship.remove(by[i]);
for k,node in groups.items():node.set('ids',','.join(str(i) for i in members[k] if i not in remove))
ET.indent(tree);dest=out/'branch.na';tree.write(dest,encoding='utf-8');read={int(p.get('instanceId')):p for p in ET.parse(dest).findall('ship/part')};errors=[];within=[]
for i in surfaces:
 v,f=mesh(read[i]);
 for tri in v[f]:
  if min(tri[:,0])<1 or abs(np.cross(tri[1]-tri[0],tri[2]-tri[0])[0])<1e-10:continue
  for u in np.arange(.1,1,.1):
   for h in (.1,.4,.8):
    q=tri[0]*(1-u)+tri[1]*u*h+tri[2]*u*(1-h);
    if q[1]<bottom or q[1]>5.578:continue
    err=abs(width(q[2],q[1])-q[0]);errors.append(err)
    if -123.25<=q[2]<=-109:within.append(err)
actual_front=mesh(read[66010])[0];actual_aft=mesh(read[66089])[0];actual_upper=mesh(read[66014])[0];actual_upper_aft=mesh(read[66015])[0];actual_belt=mesh(read[66060])[0]
seam_gaps=[*(np.linalg.norm(actual_front[index+4]-actual_aft[index]) for index in range(4)),np.linalg.norm(actual_front[6]-actual_upper[0]),np.linalg.norm(actual_front[7]-actual_upper[1]),np.linalg.norm(actual_aft[2]-actual_upper[0]),np.linalg.norm(actual_aft[3]-actual_upper[1]),np.linalg.norm(actual_upper_aft[4]-actual_upper[0]),np.linalg.norm(actual_upper_aft[5]-actual_upper[1]),np.linalg.norm(actual_upper_aft[6]-actual_upper[2]),np.linalg.norm(actual_upper_aft[7]-actual_upper[3])]
for vertex,belt_index in ((actual_aft[1],3),(actual_aft[0],2)):
 fraction=(split_z-actual_belt[belt_index,2])/(actual_belt[belt_index+4,2]-actual_belt[belt_index,2])
 seam_gaps.append(np.linalg.norm(vertex-(actual_belt[belt_index]+fraction*(actual_belt[belt_index+4]-actual_belt[belt_index]))))
old_right=base_shell[3]+((split_z-base_shell[3,2])/(base_shell[7,2]-base_shell[3,2]))*(base_shell[7]-base_shell[3])
old_gap=float(np.linalg.norm(old_right-upper_forward[1]))
assert max(seam_gaps)<1e-8,seam_gaps
report=dict(sha256=hashlib.sha256(dest.read_bytes()).hexdigest(),removed=sorted(remove),white=len(white),skin=surfaces,deck=decks,belts=belts,source_facets=len(side),max_white_deviation_m=max(within),rms_white_deviation_m=float(np.sqrt(np.mean(np.square(within)))),max_full_patch_deviation_m=max(errors),count=len(read),split_shell={"original":66010,"added":66089,"station_z_m":split_z,"prior_joint_gap_m":old_gap,"verified_joint_max_gap_m":max(seam_gaps),"vertices":8})
(out/'report.json').write_text(json.dumps(report,indent=2),'utf-8');print({k:v for k,v in report.items() if k not in ('removed','skin','deck','belts')},len(surfaces),len(decks),len(belts))
