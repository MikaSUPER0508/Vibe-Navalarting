from pathlib import Path
import sys,json,copy,hashlib,collections,xml.etree.ElementTree as E
import numpy as np
from scipy.interpolate import PchipInterpolator,CubicHermiteSpline
from scipy.optimize import lsq_linear
from scipy.sparse import coo_matrix,eye,vstack
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'tools'));import native_io as N
sys.path.insert(0,str(D.parent/'petro_v7_obj_loft'));import source as S
root=E.parse(D/'input.na').getroot();ship=root.find('ship');base={int(e.get('instanceId')):e for e in ship.findall('part')};old={p['instanceId']:p for p in json.loads((D.parent/'petro_v7_obj_loft'/'parts.json').read_text('utf8'))};audit=json.loads((D/'input_audit.json').read_text('utf8'))
tip_ids=[i for i,p in old.items() if i in base and p['zone']=='diagonal_bow' and p['station'][0]>=.75 and p['bow_level']>=13]
anchor_ids=[i for i,p in old.items() if i in base and p['zone']=='simple_anchor' and p.get('native_triangle')]
deck_ids=list(range(14152,14158))
assert len(tip_ids)==10 and len(anchor_ids)==6 and set(deck_ids)<=set(base)
removed=set(tip_ids+anchor_ids+deck_ids);parts=[]
def positive(e):
 v=N.read701(e);q=v[[0,2,6,4]]
 return q if q[:,0].mean()>=0 else v[[1,3,7,5]]
def native(q):
 q=np.array(q,float)
 assert len(q)==4
 v=np.array([q[0],q[0]*[-1,1,1],q[1],q[1]*[-1,1,1],q[3],q[3]*[-1,1,1],q[2],q[2]*[-1,1,1]])
 if N.volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 return v
def face_warp(q):
 a=np.cross(q[1]-q[0],q[2]-q[0]);b=np.cross(q[2]-q[0],q[3]-q[0]);length=np.linalg.norm(a)*np.linalg.norm(b)
 return float(np.degrees(np.arccos(np.clip(a@b/max(length,1e-20),-1,1)))) if length>1e-12 else 0.
def add(q,source_id,label,zone,**meta):
 q=np.array(q)
 if face_warp(np.roll(q,1,axis=0))<face_warp(q):q=np.roll(q,1,axis=0)
 v=native(q)
 assert N.volume(v)>1e-9,(label,q.tolist())
 parts.append(dict(v=v,source_id=source_id,label=label,zone=zone,group=old[source_id]['group'],color=base[source_id].find('color').get('hex'),**meta))

# Round the actual red-marked join on BOTH sides of the old .875 frame.
# The aft .75 frame and the waterline edge are fixed. Cubic derivatives
# agree across .875; the narrow blue deck rim follows the same curve.
frames=collections.defaultdict(lambda:collections.defaultdict(list));source_for={}
def frame_edges(q):
 choices=[]
 for k in [0,1]:
  a=q[[k,(k+1)%4]];b=q[[(k+2)%4,(k+3)%4]];choices.append((abs(a[0,1]-a[1,1])+abs(b[0,1]-b[1,1]),a,b))
 _,a,b=max(choices,key=lambda t:t[0]);back,fore=(a,b) if a[:,0].mean()>b[:,0].mean() else (b,a)
 return back[np.argsort(back[:,1])],fore[np.argsort(fore[:,1])]
for i,p in old.items():
 if i not in base or p['zone']!='diagonal_bow' or p['station'][0]<.625 or p['bow_level']<13:continue
 a,b=frame_edges(positive(base[i]));j=p['bow_level'];u,v=p['station'];frames[u][j].append(a[0]);frames[u][j+1].append(a[1]);frames[v][j].append(b[0]);frames[v][j+1].append(b[1]);source_for[(u,j)]=i
controls={u:{j:np.mean(points,axis=0) for j,points in row.items()} for u,row in frames.items()};assert all(set(range(13,19))<=set(controls[u]) for u in [.625,.75,.875,1.])
front=[controls[1.][j] for j in range(13,19)]
profile={}
for p in front:profile.setdefault(round(float(p[1]),5),[]).append(p)
Y=np.array(sorted(profile));Z=np.array([np.mean([p[2] for p in profile[y]]) for y in Y]);original_z=Z.copy();Z[-2]=min(Z[-2],Z[-1]-.012)
curve=PchipInterpolator(Y,Z,extrapolate=False)
tip_max_move=0.
def surface(u,j,v):
 global tip_max_move
 p={a:(1-v)*controls[a][j]+v*controls[a][j+1] for a in [.625,.75,.875,1.]};front=p[1.].copy();oldfront=front.copy();front[2]=float(curve(np.clip(front[1],Y[0],Y[-1])));front[0]=0.;tip_max_move=max(tip_max_move,abs(front[2]-oldfront[2]));p[1.]=front
 values=np.array([p[.75],p[1.]]);slopes=np.array([(p[.75]-p[.625])/.125,(p[1.]-p[.875])/.125]);smooth=CubicHermiteSpline([.75,1.],values,slopes)(u)
 a,b=(.75,.875) if u<=.875 else (.875,1.);t=(u-a)/(b-a);linear=(1-t)*p[a]+t*p[b];weight=S.smoothstep((smooth[1]-1.4)/1.0)
 return linear+(smooth-linear)*weight
U=np.unique(np.r_[np.linspace(.75,.875,5),np.linspace(.875,1.,5)])
tip_nodes={};tip_cells=[]
for j in range(13,18):
 V=np.linspace(0,1,3 if j==17 else 4)
 for a,b in zip(U,U[1:]):
  source_id=source_for[(.75 if a<.875-.00001 else .875,j)]
  for va,vb in zip(V,V[1:]):
   keys=[(round(float(u),7),round(float(j+v),7)) for u,v in [(a,va),(b,va),(b,vb),(a,vb)]]
   for key,(u,v) in zip(keys,[(a,va),(b,va),(b,vb),(a,vb)]):tip_nodes.setdefault(key,surface(u,j,v))
   tip_cells.append(dict(keys=keys,source_id=source_id,bow_level=j,u_interval=[float(a),float(b)],height_interval=[float(va),float(vb)]))
# Keep the same silhouette and contacts while reducing each hexahedron's
# diagonal twist. This limits the conspicuous lighting wedges produced by
# the game's independent face normals; it is a geometry correction.
keys=list(tip_nodes);index={k:i for i,k in enumerate(keys)};points=np.array([tip_nodes[k] for k in keys]);original_x=points[:,0].copy();ri=[];ci=[];data=[];targets=[];row=0
for cell in tip_cells:
 ids=[index[k] for k in cell['keys']];yz=points[ids,1:];m=np.c_[yz,np.ones(4)];coef=np.array([(-1)**a*np.linalg.det(np.delete(m,a,axis=0)) for a in range(4)]);coef/=max(np.linalg.norm(coef),1e-12)
 for i,c in zip(ids,coef):ri.append(row);ci.append(i);data.append(c*15.)
 targets.append(0.);row+=1
for h in sorted({key[1] for key in keys}):
 for ua,um,ub in zip(U,U[1:],U[2:]):
  ids=[index[(round(float(u),7),h)] for u in [ua,um,ub]];coef=np.array([1.,-2.,1.])*150.
  for i,c in zip(ids,coef):ri.append(row);ci.append(i);data.append(c)
  targets.append(float(coef@original_x[ids]));row+=1
matrix=vstack([coo_matrix((data,(ri,ci)),shape=(row,len(keys))).tocsr(),eye(len(keys),format='csr')]).tocsr();radius=np.full(len(keys),.025)
for i,(u,h) in enumerate(keys):
 if u==.75 or abs(u-U[1])<1e-7 or u==1. or h==13.:radius[i]=1e-10
fit=lsq_linear(matrix,np.r_[targets,original_x],bounds=(np.maximum(0,original_x-radius),original_x+radius+1e-12),tol=1e-9,lsmr_tol=1e-9,max_iter=100)
for key,i in index.items():tip_nodes[key][0]=fit.x[i]
for cell in tip_cells:
 q=np.array([tip_nodes[k] for k in cell.pop('keys')]);source_id=cell.pop('source_id');add(q,source_id,'Rounded transition across foremost bow join','tip_edge',**cell)
def deckcell(a,b,kind,side):
 wa,ya,za=a;wb,yb,zb=b;ia=max(0,wa-.4);ib=max(0,wb-.4)
 if kind=='center':oa,ob,ina,inb=ia,ib,-ia,-ib
 else:oa,ob,ina,inb=wa,wb,ia,ib
 v=np.array([[ob,yb+.1,zb],[inb,yb+.1,zb],[ob,yb,zb],[inb,yb,zb],[oa,ya+.1,za],[ina,ya+.1,za],[oa,ya,za],[ina,ya,za]])
 if side<0:v=v*[-1,1,1];v=v[[1,0,3,2,5,4,7,6]]
 return v
for a,b in zip(U,U[1:]):
 pa=tip_nodes[(round(float(a),7),18.)];pb=tip_nodes[(round(float(b),7),18.)];templates=[14152,14153,14154] if a<.875-.00001 else [14155,14156,14157]
 for template,kind,side in zip(templates,['center','edge','edge'],[1,1,-1]):
  v=deckcell(pa,pb,kind,side)
  if N.volume(v)<=1e-9:continue
  parts.append(dict(v=v,source_id=template,label='Blue bow rim aligned to rounded side transition' if kind=='edge' else 'Preserved user deck paint area',zone='tip_deck_join',group=old[template]['group'],color=base[template].find('color').get('hex'),side=side))

# Six large triangular inner-wall faces receive a small amount of curved
# detail. Their outer boundaries are fixed, so the opening, blue lip and
# one-piece central deck are unchanged. All generated parts remain one
# full-width mirrored 701 solid; neither pocket becomes a through hole.
tri={i:positive(base[i])[:3].copy() for i in anchor_ids}
for q in tri.values():q[:,1:]=np.round(q[:,1:]*8192)/8192
domain=unary_union([Polygon(q[:,1:]) for q in tri.values()]).buffer(.00012).buffer(-.00012)
node_xyz={};boundary_nodes=set()
def point_key(p):return (round(float(p[1]),7),round(float(p[2]),7))
for i,q in tri.items():
 for p in q:node_xyz.setdefault(point_key(p),p.copy());boundary_nodes.add(point_key(p))
anchor_faces=[]
for i,q in tri.items():
 mid=(q+np.roll(q,-1,axis=0))/2;center=q.mean(0)
 for p in list(mid)+[center]:
  key=point_key(p)
  if key not in node_xyz:node_xyz[key]=p.copy()
 for k in range(3):anchor_faces.append((i,np.array([q[k],mid[k],center,mid[(k-1)%3]])))
original={k:p.copy() for k,p in node_xyz.items()};raw_delta={}
for key,p in node_xyz.items():
 distance=domain.boundary.distance(Point(p[1:]));weight=S.smoothstep(distance/.28)
 if key in boundary_nodes or distance<.00025:weight=0.
 target=S.width(float(p[1]),float(p[2]));raw_delta[key]=weight*float(np.clip((target-p[0])*.22,-.055,.055))
factor=1.
for _ in range(20):
 for key,p in node_xyz.items():p[0]=original[key][0]+factor*raw_delta[key]
 angles=[]
 for i,q in anchor_faces:
  qq=np.array([node_xyz[point_key(p)] for p in q]);angles.append(min(face_warp(qq),face_warp(np.roll(qq,1,axis=0))))
 if max(angles)<8.:break
 factor*=.75
assert max(angles)<8.
for i,q in anchor_faces:
 qq=np.array([node_xyz[point_key(p)] for p in q])
 if face_warp(np.roll(qq,1,axis=0))<face_warp(qq):qq=np.roll(qq,1,axis=0)
 add(qq,i,'Subtle source-based anchor pocket inner curvature','anchor_detail',source_blend_factor=factor)

# Export against the live user save without reserializing the vertex data
# of any part outside these eleven selected faces.
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in removed:ship.remove(e)
nextid=max(base)+1;replacement=collections.defaultdict(list)
for p in parts:
 e=copy.deepcopy(base[p['source_id']]);e.set('instanceId',str(nextid));v=np.array(p['v']);center=np.round(v.mean(0)*32)/32;local=v-center;fmt=lambda x:format(float(np.float32(x)),'.9g');vd=e.find('vertexData')
 for j,pre in enumerate(N.PRE):
  for k,ax in enumerate('xyz'):vd.set(pre+ax,fmt(local[j,k]))
 vd.set('sym','None')
 for k,ax in enumerate('xyz'):e.find('position').set(ax,fmt(center[k]));e.find('rotation').set(ax,'0');e.find('scale').set(ax,'1')
 ship.insert(list(ship).index(ship.find('partGroups')),e);p.update(instanceId=nextid,v=N.read701(e).tolist());replacement[p['source_id']].append(nextid);nextid+=1
for g in ship.findall('./partGroups/group'):
 ids=[]
 for x in g.get('ids','').split(','):
  if not x:continue
  i=int(x);ids.extend(replacement[i] if i in removed else [i])
 g.set('ids',','.join(map(str,ids)))
 if int(g.get('primary','-1')) in removed:g.set('primary',str(replacement[int(g.get('primary'))][0]))
ship.set('description','Petropavlovsk V8 | only foremost bow edge and subtle anchor pocket details | all other user-save parts unchanged');ship.set('alwaysgeneratenewthumbnail','True');E.indent(root,space='  ');E.ElementTree(root).write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
(D/'parts.json').write_text(json.dumps(parts,ensure_ascii=False),'utf8')
report=dict(parts=len(ship.findall('part')),input_parts=len(base),removed_ids=sorted(removed),unchanged_ids=sorted(set(base)-removed),new_tip_parts=sum(p['zone']=='tip_edge' for p in parts),old_tip_parts=len(tip_ids),new_tip_deck_parts=sum(p['zone']=='tip_deck_join' for p in parts),new_anchor_wall_parts=sum(p['zone']=='anchor_detail' for p in parts),anchor_pocket_total_parts=14-len(anchor_ids)+sum(p['zone']=='anchor_detail' for p in parts),old_anchor_pocket_parts=14,anchor_detail_maximum_displacement_m=max(abs(factor*d) for d in raw_delta.values()),maximum_quad_fairing_adjustment_m=float(max(abs(fit.x-original_x))),stem_profile_original_z=original_z.tolist(),stem_profile_faired_z=Z.tolist(),stem_profile_y=Y.tolist(),tip_maximum_fore_aft_adjustment_m=tip_max_move,input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),game_runtime_test=False)
assert report['parts']<=3000
(D/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in report.items() if not k.endswith('_ids')},indent=2))
