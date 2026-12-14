from pathlib import Path
import sys,copy,hashlib
from probe import *
sys.path.insert(0,str(D.parent));from orientation import forward_score,orient
src=D/'pre_integration.na';out=D/'integrated.na';root=ET.parse(src);ship=root.find('ship');ps=parts(ship);g=ship.find("partGroups/group[@name='上层建筑']");members=[int(i) for i in g.get('ids').split(',')]; pg=ship.find('partGroups'); off=31000;added=[];removed=[]; changed=[];seams=[]
def put(p):
 i=off+len(added);p.set('instanceId',str(i));ship.insert(list(ship).index(pg),p);members.append(i);added.append(i);return i
def remove(i):
 ship.remove(ps[i]);members.remove(i);removed.append(i)
for i in range(30045,30053):
 assert ps[i].get('id')=='1299';remove(i)
for i in (12533,12542):
 p=ps[i];assert p.get('id')=='792';p.find('position').set('y','10.378');p.find('scale').set('y','1.2');changed.append(i)
# Replace the rounded continuation station by the four stored vertices of the base cabin.
join=v(ps[11949])[:4].copy();aa=v(ps[30000]);aa[4:]=join;p=ps[30000];m=ng.make_vertex_hull(30000,aa,p.find('color').get('hex'),armor=int(p.find('armor').get('value','0')),decimals=6,physics=p.get('ignorePhysics')!='true')
for tag in ('position','rotation','scale','vertexData'):p.find(tag).attrib=m.find(tag).attrib.copy()
changed.append(30000);seams.append((11949,30000,join))
# The twelve pedestal braces have identical raw tip pairs. Truncate their point by one millimeter to retain real quadrilateral end faces.
for i in range(30002,30014):
 p=ps[i];aa=v(p);original=aa.copy()
 for off0 in (0,4):
  rows=sorted((off0+j for j in range(4)),key=lambda j:aa[j,1]);u0,u1=sorted(rows[:2]);v0,v1=sorted(rows[2:]);assert np.linalg.norm(aa[u0]-aa[u1])<1e-7
  aa[u0,0]+=np.sign(aa[v0,0]-aa[u0,0])*.001
  aa[u1,0]+=np.sign(aa[v1,0]-aa[u1,0])*.001
 m=ng.make_vertex_hull(i,aa,p.find('color').get('hex'),armor=int(p.find('armor').get('value','0')),decimals=6,physics=p.get('ignorePhysics')!='true')
 for tag in ('position','rotation','scale','vertexData'):p.find(tag).attrib=m.find(tag).attrib.copy()
 changed.append(i)
# Exact deck outer edge and source upper curve at height 15.75. At each end the face closes on a neighboring native piece.
outer0=np.array([[5.508,26.658],[6.13,26.78],[6.68,27.06],[7.13,27.50],[7.429,28.055],[7.5,28.68],[7.529,30.68]])
outer1=np.array([[5.508,26.658],[6.132,26.757],[6.696,27.045],[7.143,27.49],[7.430,28.054],[7.528,28.678],[7.529,30.68]])
inn1=np.array([[5.506,26.679],[6.126,26.776],[6.684,27.06],[7.126,27.502],[7.410,28.06],[7.507,28.68],[7.479,30.68]])
inn0=outer0+inn1-outer1
expected={}
for side in (-1,1):
 def section(j):
  return np.array([[side*outer0[j,0],15.178,outer0[j,1]],[side*inn0[j,0],15.178,inn0[j,1]],[side*outer1[j,0],15.778,outer1[j,1]],[side*inn1[j,0],15.778,inn1[j,1]]])
 for j in range(6):
  aa=section(j);bb=section(j+1);raw=np.r_[bb,aa];vertices=raw[orient(raw)];i=put(ng.make_vertex_hull(off+len(added),vertices,'6B777B',armor=0,decimals=6));expected[i]=vertices
  if j:seams.append((i-1,i,aa))
# The stock lamp is placed atop the actual raised wood surface under the pedestal.
ref=parts(tree(STUDY[0]));lamp=copy.deepcopy(ref[3289]);assert lamp.get('id')=='420';lamp.find('position').attrib={'x':'0','y':'27.062542','z':'31.35'};lampid=put(lamp)
g.set('ids',','.join(map(str,members)));ET.indent(root,space='  ');out.write_bytes(ET.tostring(root.getroot(),encoding='utf-8').replace(bytes([10]),bytes([13,10]))+bytes([13,10]));new=parts(tree(out));worst=0;worstfloor=0
for i,j,z in seams:
 a,b=v(new[i]),v(new[j]);worst=max(worst,max(np.linalg.norm(a[np.argmin(np.linalg.norm(a-s,axis=1))]-b[np.argmin(np.linalg.norm(b-s,axis=1))]) for s in z))
for side in (-1,1):
 for j in range(6):
  wall=31000+j+(6 if side==1 else 0);srcdeck=30014+j; vs=v(new[srcdeck]);
  for q in (outer0[j],outer0[j+1]):
   pp=np.array([side*q[0],15.178,q[1]]);a=v(new[wall]);worstfloor=max(worstfloor,min(np.linalg.norm(vs-pp,axis=1))+min(np.linalg.norm(a-pp,axis=1)))
assert max(worst,worstfloor)<.001,(worst,worstfloor)
bads=[]; oldids=set(parts(tree())); stats=[]
for i,p in new.items():
 if p.get('id')!='701':continue
 a,f=ng.mesh(p);vol=ng.volume(a,f);n1=np.cross(a[1]-a[0],a[2]-a[0])[2];n2=np.cross(a[1]-a[2],a[3]-a[2])[2];d=a[:4,2].mean()-a[4:,2].mean()
 if i not in oldids:
  stats.append([vol,n1,n2,d]);assert min(vol,n1,n2,d)>0,(i,vol,n1,n2,d)
 elif min(vol,n1,n2,d)<=0:bads.append(i)
assert all(max(np.linalg.norm(v(new[i])-a,axis=1))<.001 for i,a in expected.items()); assert len(new)==len(ship.findall('part'));assert all(new[i].get('ignorePhysics')=='true' for i in [lampid]);report=dict(source=hashlib.sha256(src.read_bytes()).hexdigest(),sha256=hashlib.sha256(out.read_bytes()).hexdigest(),parts=len(new),increase=len(new)-len(oldids),changed=changed,added=added,removed=removed,bulwark_shared_section_worst_m=worst,bulwark_deck_outer_seam_worst_m=worstfloor,mins_new_701=np.min(stats,0).tolist(),baseline_orientation_or_volume_review=bads);(D/'integrated.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(report)
