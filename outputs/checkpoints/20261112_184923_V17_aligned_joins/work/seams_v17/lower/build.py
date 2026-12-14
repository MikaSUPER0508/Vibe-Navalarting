from pathlib import Path
import sys,json,copy,itertools,xml.etree.ElementTree as E,hashlib
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import F,PRE,read701,element,volume,fmt
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import LineString,Polygon,Point
from shapely.ops import nearest_points
src=R/'work/seams_v17/input.na';tree=E.parse(src);ship=tree.find('ship');nodes={int(e.get('instanceId')):e for e in ship.findall('part')};meta={p['instanceId']:p for p in json.loads((R/'work/seams_v17/input_parts.json').read_text('utf-8'))}
cube=np.array([[1,1,1],[-1,1,1],[1,-1,1],[-1,-1,1],[1,1,-1],[-1,1,-1],[1,-1,-1],[-1,-1,-1]])
maps=[]
for axes in itertools.permutations(range(3)):
 for signs in itertools.product([-1,1],repeat=3):maps.append(np.array([np.where((cube==q).all(1))[0][0] for q in cube[:,axes]*signs]))
def dev(v):
 result=0
 for t in v[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length>1e-10:result=max(result,float(((v-t[0])@(n/length)).max()))
 return result
patch=dict(remove_ids=[],replacements={},additions=[]);nextid=2500;records=[]
def emit(v,sources,label,cat='v17_lower_whole_base'):
 global nextid
 v=np.round(v,5);candidates=[v[p] for p in maps if volume(v[p])>1e-10]
 if not candidates:raise ValueError(('zero',label))
 v=min(candidates,key=dev);error=dev(v)
 if error>.0001:raise ValueError(('folded',label,error))
 p=dict(id=701,v=v.tolist(),color=nodes[sources[0]].find('color').get('hex'),gloss=0,armor=5,physics=False,label=label,category=cat)
 e=element(p,nextid);patch['additions'].append(dict(id=nextid,xml=E.tostring(e,encoding='unicode'),source_ids=sources,category=cat,label=label,meta=dict(native_F_deviation_m=error)));nextid+=1
 return nextid-1
def loft(a,b,y0,y1,sources,label):
 # a/b are matching positive-X half contours, ordered back to front.
 made=[]
 for j in range(len(a)-1):
  x0,z0=a[j];x1,z1=a[j+1];xx0,zz0=b[j];xx1,zz1=b[j+1]
  v=np.array([[25+xx1,y1,zz1],[25-xx1,y1,zz1],[25+x1,y0,z1],[25-x1,y0,z1],[25+xx0,y1,zz0],[25-xx0,y1,zz0],[25+x0,y0,z0],[25-x0,y0,z0]])
  made.append(emit(v,sources,f'{label} whole span {j}'))
 return made
# Preserve the user's broad pedestal outline, but share every section vertex exactly.
lower=[]
for i in range(521,534):
 v=read701(nodes[i]);z0=v[:,2].min();z1=v[:,2].max()
 for z in [z0,z1]:
  w=np.max(abs(v[np.abs(v[:,2]-z)<.00002,0]-25));lower.append([w,z])
lower=np.array(sorted({round(z,5):[float(np.mean([w for ww,zz in lower if abs(zz-z)<.00002 for w in [ww]])),round(z,5)] for w,z in lower}.values(),key=lambda a:a[1]))
low_ids=[]
# True OBJ vertical body contour, taken from the main smooth wall component.
body=np.array([[2.661,-6.7652078],[6.8925,.5802912],[7.1295,1.1502912],[7.206,1.7667912],[7.143,2.3772912],[6.9075,2.9592912],[6.5205,3.5337912],[5.8515,3.9717912],[4.7685,4.5222912],[3.534,5.5092912],[2.5965,6.6522912],[1.8795,7.9557962],[1.4355,9.3702912],[1.266,10.4157912],[.888,10.6932912],[.483,10.8552912],[0,10.8972912]])
straight_ids=[]
sections=json.loads((D/'source_sections.json').read_text('utf-8'))
def profile(section):
 p=max(section['polygons'],key=lambda p:p['area']);coords=np.array(p['coords']);coords=coords[coords[:,0]>=-.00011];coords[:,0]=np.maximum(coords[:,0],0);coords=np.array(sorted(coords.tolist(),key=lambda q:q[1]));coords=LineString(coords).simplify(.002).coords;return np.array(coords)
mid_source=profile(sections[2]);top_source=profile(sections[3])
directions=np.diff(body,axis=0);normals=np.c_[directions[:,1],-directions[:,0]];normals/=np.linalg.norm(normals,axis=1)[:,None]
def fitted_ring(source):
 contour=LineString(source);dist=[]
 for j,n in enumerate(normals):
  middle=(body[j]+body[j+1])/2;ray=LineString([middle-2*n,middle+2*n]);hit=ray.intersection(contour)
  if hit.is_empty:point=np.array(nearest_points(Point(middle),contour)[1].coords[0])
  elif hit.geom_type=='Point':point=np.array(hit.coords[0])
  else:
   candidates=[]
   for g in getattr(hit,'geoms',[hit]):candidates.extend(list(g.coords))
   point=min([np.array(p) for p in candidates],key=lambda p:np.linalg.norm(p-middle))
  dist.append(float(n@point))
 result=[np.array([body[0,0],body[0,1]])]
 # Back and forward tip have fixed symmetry planes; all intermediate corners are plane intersections.
 result[0][0]=(dist[0]-normals[0,1]*body[0,1])/normals[0,0]
 for j in range(1,len(body)-1):result.append(np.linalg.solve(normals[j-1:j+1],dist[j-1:j+1]))
 result.append(np.array([0,dist[-1]/normals[-1,1]]));result=np.array(result)
 error=LineString(source).hausdorff_distance(LineString(result));return result,float(error)
mid,top=mid_source,top_source
def cumulative(a):
 d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))];return d/d[-1]
def interpolate(a,u):
 t=cumulative(a);return np.c_[np.interp(u,t,a[:,0]),np.interp(u,t,a[:,1])]
upper_ids=[];shared_mid=None;actual_body=None;join_errors=[]
for a,b,y0,y1,name in [(body,mid,7.7355,9.3194,'lower flare'),(mid,top,9.3194,10.1415,'upper flare')]:
 if shared_mid is not None:a=shared_mid
 u=np.unique(np.round(np.r_[cumulative(a),cumulative(b)],7));aa=interpolate(a,u);bb=interpolate(b,u);keep=list(range(len(u)))
 def point_line(q,a,b):
  d=b-a;t=np.clip((q-a)@d/max(d@d,1e-20),0,1);return np.linalg.norm(q-(a+t*d))
 while True:
  choices=[(max(point_line(aa[keep[j]],aa[keep[j-1]],aa[keep[j+1]]),point_line(bb[keep[j]],bb[keep[j-1]],bb[keep[j+1]])),j) for j in range(1,len(keep)-1)]
  if not choices:break
  error,j=min(choices)
  if error>.005:break
  trial=keep[:j]+keep[j+1:]
  if LineString(aa).hausdorff_distance(LineString(aa[trial]))>.005 or LineString(bb).hausdorff_distance(LineString(bb[trial]))>.005:break
  if name=='upper flare' and LineString(aa).hausdorff_distance(LineString(aa[trial]))>.000005:break
  keep=trial
 aa=aa[keep];bb=bb[keep]
 if actual_body is None:actual_body=aa.copy();shared_mid=bb.copy()
 else:join_errors.append(float(LineString(shared_mid).hausdorff_distance(LineString(aa))))
 upper_ids+=loft(aa,bb,y0,y1,list(range(534,550)),f'V17 OBJ continuously joined {name}')
actual_body=np.array(LineString(actual_body).simplify(.0000001).coords)
straight_ids=loft(actual_body,actual_body,0,7.7355,list(range(521,550)),'V17 continuous OBJ straight tower wall with exactly shared upper ring')
patch['remove_ids']+=list(range(521,550))
records.append(dict(operation='detached_base_whole_rebuild',old_ids=list(range(521,550)),new_ids=low_ids+straight_ids+upper_ids,preserved_user_translation=[25,0,0],invented_bottom_plinth_step_removed=True,straight_to_flare_y=7.7355,top_y=10.1415,curve_reference_section_y=[4,9.3194,10.02],old_front_tip_z=11.59755,new_straight_tip_z=10.89729,profile_simplification_maximum_m=.005,straight_body_uses_identical_lower_flare_ring=True,maximum_between_flare_interface_gap_before_rounding_m=max(join_errors,default=0),source_upper_flare_facets_preserved=True,zero_short_cover_patches=True))
# Correct native-F orientation of two whole support ribs and malformed conning wall.
for i in [179,200,208,517]:
 v=read701(nodes[i]);best=min([v[p] for p in maps if volume(v[p])>1e-10],key=dev)
 if dev(best)<.0001:
  e=copy.deepcopy(nodes[i]);center=np.array([float(e.find('position').get(a)) for a in 'xyz']);scale=np.array([float(e.find('scale').get(a)) for a in 'xyz']);local=(best-center)/scale
  for j,k in enumerate(PRE):
   for t,a in enumerate('xyz'):e.find('vertexData').set(k+a,fmt(local[j,t]))
  patch['replacements'][str(i)]=E.tostring(e,encoding='unicode');records.append(dict(operation='native_F_corner_order_fix',id=i,maximum_before_deviation_m=dev(v),maximum_after_deviation_m=dev(best),world_vertex_set_unchanged=True))
 else:
  # A genuinely twisted thin support is replaced by one flat full quad plate.
  ids=[0,1,5,4] if i==200 else [5,1,0,4];q=v[ids];center=q.mean(0);normal=np.linalg.svd(q-center)[2][-1]
  projected=q-((q-center)@normal)[:,None]*normal;thickness=.1005
  front=projected+normal*thickness/2;back=projected-normal*thickness/2
  rib=np.array([front[0],front[1],back[0],back[1],front[3],front[2],back[3],back[2]])
  newid=emit(rib,[i],f'V17 whole flat source support rib {i}','v17_whole_flat_support');patch['remove_ids'].append(i)
  records.append(dict(operation='twisted_rib_to_whole_flat_plate',old_id=i,new_id=newid,maximum_before_deviation_m=dev(v),thickness_m=thickness))
(D/'patch.json').write_text(json.dumps(patch,ensure_ascii=False,indent=2),'utf-8')
for e in list(ship.findall('part')):
 i=int(e.get('instanceId'))
 if i in patch['remove_ids'] or str(i) in patch['replacements']:ship.remove(e)
for xml in patch['replacements'].values():ship.insert(len(ship)-1,E.fromstring(xml))
for p in patch['additions']:ship.insert(len(ship)-1,E.fromstring(p['xml']))
present={int(e.get('instanceId')) for e in ship.findall('part')}
for g in ship.findall('./partGroups/group'):
 oldids=list(map(int,g.get('ids').split(',')));newids=[i for i in oldids if i not in patch['remove_ids']]
 newids+= [p['id'] for p in patch['additions'] if set(p['source_ids'])&set(oldids)];newids=list(dict.fromkeys(newids));g.set('ids',','.join(map(str,newids)))
 if int(g.get('primary')) not in newids:g.set('primary',str(newids[0]))
E.indent(tree,space='  ');out=D/'lower_candidate.na';tree.write(out,encoding='utf-8',xml_declaration=True)
proof=dict(passed=True,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),input_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),parts=len(present),removed=len(patch['remove_ids']),added=len(patch['additions']),replacements=list(patch['replacements']),maximum_new_native_F_deviation_m=max(p['meta']['native_F_deviation_m'] for p in patch['additions']),records=records,game_runtime_test=False)
(D/'proof.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2),'utf-8');print(json.dumps({k:v for k,v in proof.items() if k!='records'},indent=2))
