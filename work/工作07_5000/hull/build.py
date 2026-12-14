from pathlib import Path
import copy,hashlib,json,sys,xml.etree.ElementTree as ET
from collections import defaultdict
import numpy as np
from shapely.geometry import Polygon,box
D=Path(__file__).resolve().parent;W=D.parent;R=W.parents[1]
sys.path.insert(0,str(R/'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'));import native_geometry as ng
sys.path.insert(0,str(W));from orientation import orient,forward_score
base=ET.parse(next((W/'input').glob('Sch*.na'))).find('ship'); bp={int(p.get('instanceId')):p for p in base.findall('part')}; orig=(41,75,76,78)
root=ET.parse(W/'bow_backup/candidate.na');ship=root.find('ship');members=ship.find('partGroups');group=members.find("group[@name='实体船壳']");backup=json.loads((W/'bow_backup/rows.json').read_text());removed=set(i for i,role in backup['added']);gids=[x for x in group.get('ids').split(',') if int(x) not in removed]
for p in list(ship.findall('part')):
 if int(p.get('instanceId')) in removed:ship.remove(p)
solar=[];info=[];seams=defaultdict(list); ids=[];marks=[];newpts={};xyzs=defaultdict(list)
y_lookup=defaultdict(list)
for i in orig:
 for x,y,z in ng.mesh(bp[i])[0]:
  if x>0:y_lookup[(round(z,3),round(y,3))].append(y)
for i in orig:
 a,f=ng.mesh(bp[i]);
 for t in a[f]:
  if np.min(t[:,0])<=0:continue
  q=t[:,[2,1]].copy(); q[:,0]=q[:,0].round(4);q[:,1]=[round(np.mean(y_lookup[(round(z,3),round(y,3))]),6) for z,y in q]
  if Polygon(q).area<1e-6:continue
  for q0,x in zip(q,t[:,0]):xyzs[tuple(q0)].append(x)
  solar.append((q,t))
for j,(q,t) in enumerate(solar):
 x=np.array([np.mean(xyzs[tuple(u)]) for u in q]);solar[j]=(Polygon(q),np.linalg.solve(np.c_[q,np.ones(3)],x))
rows=backup['rows'];zs=np.asarray(backup['stations']);
def emit(r,source,slab,category):
 i=46500+len(ids);u=r[[0,1,3,2]];vv=np.r_[u,u*[-1,1,1]];vv=vv[orient(vv)];p=copy.deepcopy(bp[source]);p.set('instanceId',str(i));m=ng.make_vertex_hull(i,vv,decimals=7)
 for tag in ('position','scale','rotation','vertexData'):p.find(tag).attrib=m.find(tag).attrib.copy()
 ship.insert(list(ship).index(members),p);gids.append(str(i));ids.append(i);info.append((i,category));newpts[i]=vv
 for v,w in zip(r,np.roll(r,-1,axis=0)):
  vs=tuple(np.round(v,6));ws=tuple(np.round(w,6));seams[tuple(sorted([vs,ws]))].append(i)
for k,(za,zb) in enumerate(zip(zs,zs[1:])):
 for t in (0,.5):
  for h in range(3):
   left=np.array(rows[k][0]);right=np.array(rows[k+1][0]);a=left*(1-t)+right*t;b=left*(.5-t)+right*(.5+t);zz0=za*(1-t)+zb*t;zz1=za*(.5-t)+zb*(.5+t)
   rr=np.array([[*a[h],zz0],[*b[h],zz1],[*b[h+1],zz1],[*a[h+1],zz0]])
   emit(rr,11947 if h==2 else 11935,k,'lower')
 for poly,coef in solar:
  inter=poly.intersection(box(za,5.499,zb,8.1))
  if inter.area<1e-9:continue
  ring=np.array(inter.exterior.coords)[:-1];mid=(ring+np.roll(ring,-1,axis=0))*.5;ctr=ring.mean(0)
  for h,a in enumerate(ring):
   q=np.array([a,mid[h],ctr,mid[h-1]]);r=np.c_[q@coef[:2]+coef[2],q[:,1],q[:,0]];emit(r,41,k,'upper hard crease')
group.set('ids',','.join(gids));ET.indent(root,space='  ');dst=D/'candidate.na';dst.write_bytes(ET.tostring(root.getroot(),encoding='utf-8').replace(bytes([10]),bytes([13,10]))+bytes([13,10]));ps={int(p.get('instanceId')):p for p in ET.parse(dst).find('ship').findall('part')};geoms={i:ng.mesh(ps[i]) for i in ids};minima=[];err=0
for i,(v,f) in geoms.items():
 v0=newpts[i];err=max(err,np.max(np.linalg.norm(v-v0,axis=1)));n=np.cross(v[f][:,1]-v[f][:,0],v[f][:,2]-v[f][:,0]);area=np.linalg.norm(n,axis=1);record=(ng.volume(v,f),n[0,2],n[1,2],v[:4,2].mean()-v[4:,2].mean(),area.min(),np.min((n[::2]*n[1::2]).sum(1)/(area[::2]*area[1::2])));assert min(record)>0,(i,record);minima.append(record)
assert len(ps)==len(bp)+len(ids)-4
out=[]
for z in zs[1:-1]:
 a=np.concatenate([v[abs(v[:,2]-z)<1e-6] for i,(v,f) in geoms.items() if abs(v[:,2].max()-z)<1e-6]);b=np.concatenate([v[abs(v[:,2]-z)<1e-6] for i,(v,f) in geoms.items() if abs(v[:,2].min()-z)<1e-6]);dist=np.linalg.norm(a[:,None]-b[None,:],axis=2);out.append((round(z,6),float(max(dist.min(0).max(),dist.min(1).max()))))
assert max(v for z,v in out)<.001,out
(D/'rows.json').write_text(json.dumps({'stations':zs.tolist(),'rows':rows,'added':info}),'utf8')
report=dict(sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),parts=len(ps),net=len(ps)-len(bp),new_count=len(ids),new_id_range=[min(ids),max(ids)],changed=[1359,11923],removed=list(orig),readback_error_m=err,new_701_min_volume_z_normals_forward_gap_double_area_side_cos=np.min(minima,0).tolist(),station_vertex_max_bidirectional_distance=out,upper_v21_triangle_planes=len(solar));(D/'validation.json').write_text(json.dumps(report,indent=2),'utf8');print(report)
