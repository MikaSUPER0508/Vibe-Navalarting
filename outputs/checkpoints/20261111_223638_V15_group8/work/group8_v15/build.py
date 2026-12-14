"""Rebuild selected current group, preserving all non-selected XML parts and groups."""
from pathlib import Path
import sys,json,copy,re,collections,hashlib,itertools,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;O=R/'outputs';O.mkdir(exist_ok=True)
sys.path.insert(0,str(R/'work/tools'));from native_io import F,PRE,read701,element,volume,fmt,digest,rounded
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon,MultiPoint,LineString,box
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
tree=E.parse(D/'input.na');ship=tree.find('ship');xml={int(e.get('instanceId')):e for e in ship.findall('part')};meta={p['instanceId']:p for p in json.loads((D/'previous_parts.json').read_text('utf8'))};groups=ship.find('partGroups');target=set(map(int,next(g for g in groups if g.get('hotkey')=='8').get('ids').split(',')));vertices={i:read701(e) for i,e in xml.items() if e.get('id')=='701'}
changes={};added=[];records=[];nextid=max(xml)+1
def clean(p,tol=.00005):
 return p.simplify(tol,preserve_topology=True).buffer(0)
def parts(g):return [p for p in ([g] if g.geom_type=='Polygon' else getattr(g,'geoms',[])) if p.geom_type=='Polygon' and p.area>1e-9]
def cells(g):
 """Quads first; real outline vertices are never triangulated into wall fragments."""
 out=[]
 for p in parts(g):
  p=clean(p);q=np.array(p.exterior.coords[:-1])
  if not p.interiors and abs(p.convex_hull.area-p.area)<.00002:
   if len(q)<=4:out.append(q);continue
   # Every exterior edge is represented once. No diagonals cut a flat exterior face.
   if len(q)%2:q=np.insert(q,2,(q[1]+q[2])/2,axis=0)
   center=np.array(p.representative_point().coords[0])
   out.extend(np.array([center,q[j],q[(j+1)%len(q)],q[(j+2)%len(q)]]) for j in range(0,len(q),2));continue
  ts=list(constrained_delaunay_triangles(p).geoms)
  while True:
   best=None
   for i,a in enumerate(ts):
    for j in range(i+1,len(ts)):
     if a.boundary.intersection(ts[j].boundary).length<.000001:continue
     u=clean(a.union(ts[j]),.000005)
     if u.geom_type=='Polygon' and not u.interiors and len(u.exterior.coords)<=5 and abs(u.convex_hull.area-u.area)<.000001:
      score=u.area
      if best is None or score>best[0]:best=(score,i,j,u)
   if best is None:break
   _,i,j,u=best;ts[i]=u;ts.pop(j)
  out.extend(np.array(p.exterior.coords[:-1]) for p in ts)
 return out
def addprism(q,b,source,cat,label):
 global nextid
 q=np.round(q,5);b=np.round(b,5)
 if len(q)==4:
  u=np.linalg.svd(q-q.mean(0))[2][:2];h=MultiPoint((q-q.mean(0))@u.T).convex_hull
  if h.geom_type=='Polygon' and len(h.exterior.coords)==4:
   idx=[int(np.argmin(np.linalg.norm((q-q.mean(0))@u.T-c,axis=1))) for c in np.array(h.exterior.coords[:-1])];q=q[idx];b=b[idx]
 if len(q)==3:
  # A genuine irregular interior remainder is a wedge, never a split flat external wall.
  q=np.r_[q,q[-1:]];b=np.r_[b,b[-1:]]
 v=np.round([q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],5)
 if volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 if volume(v)<1e-10:return None
 p=dict(id=701,v=v.tolist(),color=xml[source[0]].find('color').get('hex'),gloss=float(xml[source[0]].find('color').get('gloss','0')),armor=float(xml[source[0]].find('armor').get('value','5')),physics=xml[source[0]].get('ignorePhysics')!='true',category=cat,label=label,source_ids=source,instanceId=nextid)
 e=element(p,nextid);nextid+=1;added.append((e,p));return p['instanceId']
def replace(ids,newids):
 assert newids
 for i in ids:changes[i]=list(newids)

# Rebuild actual vertical solids as coherent whole footprints, following Invincible's solid-wall method.
cats=['bridge_sill_inner_core','bridge_v8_sill_solid','primary_building','solid_building','bridge_window_room','bridge_core','bridge_v9_solid_bulwark']
clusters=collections.defaultdict(list)
for i,v in vertices.items():
 if i not in target or meta[i]['category'] not in cats:continue
 ys=np.unique(v[:,1]);
 if len(ys)!=2:continue
 lo,hi=ys;top=MultiPoint(v[v[:,1]==hi][:,[0,2]]).convex_hull;bottom=MultiPoint(v[v[:,1]==lo][:,[0,2]]).convex_hull
 if top.geom_type!='Polygon' or bottom.geom_type!='Polygon':continue
 if top.hausdorff_distance(bottom)>.00005:continue # taper caps retain their exact native outline.
 clusters[(meta[i]['category'],round(lo,5),round(hi,5),xml[i].find('color').get('hex'),xml[i].get('ignorePhysics','false'))].append((i,top))
# Vertical source splits with exactly equal footprint join into a single wall-height solid.
entries=[]
for key,ps in clusters.items():
 cat,lo,hi,_,_=key;g=clean(unary_union([p for i,p in ps]));original_geo=g
 # The old sill "solids" were thin disconnected skins around a closed room.
 # Rebuild their permitted plain solid interior from the actual complete outer contour.
 if cat=='bridge_v8_sill_solid' and len(ps)>5:g=g.convex_hull.simplify(.001,preserve_topology=True)
 elif cat in ['bridge_sill_inner_core','bridge_core','primary_building'] and g.area>1:
  h=g.convex_hull.simplify(.001,preserve_topology=True)
  if h.area-g.area<g.area*.025:g=h
 entries.append(dict(cat=cat,lo=lo,hi=hi,geo=g,ids=[i for i,p in ps],filled_internal_area=max(0,g.area-original_geo.area)))
while True:
 joined=False
 for aidx,a in enumerate(entries):
  for bidx,b in enumerate(entries[aidx+1:],aidx+1):
   if a['cat']==b['cat'] and abs(a['hi']-b['lo'])<.00001 and a['geo'].symmetric_difference(b['geo']).area<.0001:
    a['hi']=b['hi'];a['ids']+=b['ids'];entries.pop(bidx);joined=True;break
  if joined:break
 if not joined:break
for c,a in enumerate(entries):
 ids=a['ids'];qs=cells(a['geo']);
 if len(qs)>=len(ids):continue
 new=[]
 for j,q in enumerate(qs):
  n=addprism(np.c_[q[:,0],np.full(len(q),a['hi']),q[:,1]],np.c_[q[:,0],np.full(len(q),a['lo']),q[:,1]],ids,a['cat'],f'V15 whole solid {a["cat"]} {c} region{j}')
  if n:new.append(n)
 if len(new)<len(ids):replace(ids,new);records.append(dict(operation='whole_vertical_solid',category=a['cat'],source_ids=ids,new_ids=new,before=len(ids),after=len(new),internal_area_filled_m2=a['filled_internal_area'],outline_hausdorff_m=a['geo'].convex_hull.hausdorff_distance(clean(unary_union([MultiPoint(vertices[i][:,[0,2]]).convex_hull for i in ids])).convex_hull)))

# Rebuild old planar side-return islands from their shared generating plane, eliminating sliver wedges.
original=json.loads(Path('D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/v14_v9_rework/input_parts.json').read_text('utf8'));original={p['instanceId']:p for p in original}
sidegroups=collections.defaultdict(list)
for i in target:
 if i in vertices and meta[i]['category']=='v14_solid_side_return':sidegroups[re.search(r'plane(\d+)',meta[i]['label']).group(1)].append(i)
for key,ids in sidegroups.items():
 if len(ids)<2:continue
 sv=np.array(original[meta[ids[0]]['meta']['source_ids'][0]]['v'])[[0,1,5,4]];n=np.linalg.svd(sv-sv.mean(0))[2][-1];n*=1 if n[np.argmax(abs(n))]>0 else -1
 u=np.cross(n,[0,1,0]);
 if np.linalg.norm(u)<.01:u=np.cross(n,[1,0,0])
 u/=np.linalg.norm(u);w=np.cross(n,u);allv=np.concatenate([vertices[i] for i in ids]);projections=allv@n;lo,hi=float(projections.min()),float(projections.max());polys=[MultiPoint(np.c_[vertices[i]@u,vertices[i]@w]).convex_hull for i in ids];geo=clean(unary_union(polys),.0002)
 hull=geo.convex_hull.simplify(.002,preserve_topology=True);fill=hull.area-geo.area
 if fill<max(.001,geo.area*.01):geo=hull
 qs=cells(geo)
 if len(qs)>=len(ids):continue
 new=[]
 for j,q in enumerate(qs):
  a=q[:,0,None]*u+q[:,1,None]*w+hi*n;b=q[:,0,None]*u+q[:,1,None]*w+lo*n
  k=addprism(a,b,ids,'v15_monolithic_side_return',f'V15 whole planar side return {key} region{j}')
  if k:new.append(k)
 if len(new)<len(ids):replace(ids,new);records.append(dict(operation='single_plane_return',plane=key,source_ids=ids,new_ids=new,before=len(ids),after=len(new),filled_sliver_area_m2=max(0,fill),maximum_plane_rounding_m=float(np.max(abs(allv@n-np.clip(allv@n,lo,hi))))))

# Flat top coverings use one quad per outline span, retaining thickness and support-plane height.
floor=collections.defaultdict(list)
for i in target:
 if i not in vertices or meta[i]['category']!='v14_copied_metal_floor':continue
 v=vertices[i];lo,hi=v[:,1].min(),v[:,1].max();floor[(round(lo,5),round(hi,5))].append(i)
for (lo,hi),ids in floor.items():
 polygons=[MultiPoint(vertices[i][:,[0,2]]).convex_hull for i in ids];geo=clean(unary_union(polygons),.0001);qs=cells(geo)
 if len(qs)>=len(ids):continue
 new=[]
 for j,q in enumerate(qs):
  k=addprism(np.c_[q[:,0],np.full(len(q),hi),q[:,1]],np.c_[q[:,0],np.full(len(q),lo),q[:,1]],ids,'v15_copied_metal_floor',f'V15 continuous copied upper finish Y{hi} region{j}')
  if k:new.append(k)
 if len(new)<len(ids):replace(ids,new);records.append(dict(operation='copied_floor_quad',source_ids=ids,new_ids=new,before=len(ids),after=len(new),surface_y=hi,thickness=hi-lo,outline_hausdorff_m=geo.hausdorff_distance(unary_union(polygons))))

# Missing original OBJ return walls are rebuilt as full solid quad panels with mitered corners.
wallref=json.loads((R/'work/group8_reference/lower_return_boundaries.json').read_text('utf8'));long=wallref['left_outer_long_return'];arc=wallref['left_outer_rear_curve'];xz=np.array(list(reversed(arc['XZ']))+long['rear_low_segment']['XZ'][1:]+long['forward_high_segment']['XZ'][1:]);width=.03
inner=[]
norms=[]
for a,b in zip(xz,xz[1:]):
 tangent=(b-a)/np.linalg.norm(b-a);norms.append(np.array([-tangent[1],tangent[0]]))
for j,p in enumerate(xz):
 if j==0:inner.append(p-width*norms[0]);continue
 if j==len(xz)-1:inner.append(p-width*norms[-1]);continue
 n1,n2=norms[j-1],norms[j];inner.append(p-np.linalg.solve(np.array([n1,n2]),np.array([width,width])))
inner=np.array(inner);newwalls=[];style_id=next(i for i in target if meta[i]['category']=='bridge_lower_rear_backing')
for side in [-1,1]:
 outer=xz.copy();inside=inner.copy();outer[:,0]*=side;inside[:,0]*=side
 for j in range(len(outer)-1):
  top=long['forward_high_segment']['top_Y'] if j==len(outer)-2 else arc['upper_Y'];bottom=arc['lower_Y'];a,b=outer[j:j+2];ia,ib=inside[j:j+2]
  q=np.array([[a[0],top,a[1]],[b[0],top,b[1]],[b[0],bottom,b[1]],[a[0],bottom,a[1]]]);back=np.array([[ia[0],top,ia[1]],[ib[0],top,ib[1]],[ib[0],bottom,ib[1]],[ia[0],bottom,ia[1]]])
  k=addprism(q,back,[style_id],'v15_obj_full_return_wall',f'V15 OBJ complete lower return side{side} segment{j}')
  if k:
   newwalls.append(k);added[-1][1].update(source_ids=[],obj_reference='lower_return_boundaries.json',obj_triangles=long['source_triangles'] if j>=4 else arc['source_triangles'],outer_panel_thickness_m=width,real_curve_facet=j<4,flat_long_return=j>=4)
records.append(dict(operation='missing_OBJ_full_return_walls',source_ids=[],new_ids=newwalls,before=0,after=len(newwalls),flat_panels_per_side=2,curve_facets_per_side=4,mitered_shared_edges=True,thickness_m=width))

for i in changes:ship.remove(xml[i])
for e,p in added:
 if int(e.get('instanceId')) in {j for v in changes.values() for j in v}|set(newwalls):ship.insert(len(ship)-1,e)
 else:continue
valid={int(e.get('instanceId')) for e in ship.findall('part')}
for g in groups:
 oldids=list(map(int,g.get('ids').split(',')));newids=list(dict.fromkeys(j for i in oldids for j in changes.get(i,[i]) if j in valid));g.set('ids',','.join(map(str,newids)));g.set('primary',str(changes.get(int(g.get('primary')), [int(g.get('primary'))])[0]))
 if g.get('hotkey')=='8':g.set('ids',g.get('ids')+','+','.join(map(str,newwalls)))
# User-adjusted rib 456 alone retained extra decimals from the game; normalize without relocating it.
precision_rounding={}
if 456 in target and 456 in valid:
 e=xml[456];r=rounded(e);world=np.round(read701(e),5);center=np.array([float(r.find('position').get(a)) for a in 'xyz']);assert all(abs(float(r.find('scale').get(a))-1)<1e-10 for a in 'xyz')
 for j,k in enumerate(PRE):
  for t,a in enumerate('xyz'):r.find('vertexData').set(k+a,fmt(world[j,t]-center[t]))
 err=float(np.max(abs(read701(r)-read701(e))));assert err<=.0000051
 for child in e:
  match=r.find(child.tag)
  if match is not None:child.attrib.clear();child.attrib.update(match.attrib)
 precision_rounding[456]=dict(operation='round_only',maximum_vertex_change_m=err)
ship.set('description','V15 | current V14B group 8 OBJ rework | whole planar walls | original sill curves preserved');ship.set('alwaysgeneratenewthumbnail','True');E.indent(tree,space='  ');path=O/'HMS St Vincent V15 - Group8 OBJ Bridge No Mast.na';tree.write(path,encoding='utf-8',xml_declaration=True)
final=ship.findall('part');lookup={int(e.get('instanceId')):e for e in final};assert len(final)<=1500
assert all(E.tostring(lookup[i])==E.tostring(xml[i]) for i in xml if i not in target)
assert all(i in target for i in changes)
for i,e in lookup.items():
 if e.get('id')=='701':assert volume(read701(e))>0,(i,volume(read701(e)))
assert all(set(map(int,g.get('ids').split(',')))<=valid for g in groups)
locked=[i for i in target if i!=456 and meta[i]['category'] in ['bridge_sill_outer_panel','bridge_lower_profile_baffle','bridge_complete_stiffener','bridge_side_porthole','bridge_window','lower_bridge_window']]
assert all(i in lookup and E.tostring(lookup[i])==E.tostring(xml[i]) for i in locked)
outparts=[]
newmeta={p['instanceId']:p for e,p in added}
for i,e in lookup.items():
 p=copy.deepcopy(newmeta.get(i,meta.get(i,{})));p['instanceId']=i
 if e.get('id')=='701':p.update(v=read701(e).tolist(),faces=F.tolist(),id=701)
 outparts.append(p)
summary=dict(file=str(path),parts=len(final),input_parts=len(xml),input_sha256=digest(D/'input.na'),sha256=digest(path),group8_before=len(target),group8_after=len(set(map(int,next(g for g in groups if g.get('hotkey')=='8').get('ids').split(',')))),removed_parts=len(changes),new_parts=len(valid-set(xml)),outside_group_preserved=len(set(xml)-target),locked_curve_detail_parts=len(locked),precision_rounding=precision_rounding,game_runtime_test=False)
for name,obj in [('summary',summary),('mapping',{i:changes.get(i,[i]) for i in xml}),('planar_rebuild',records),('parts',outparts),('validation',dict(passed=True,**summary))]:(D/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2),'utf8')
print(json.dumps(summary,indent=2));print('operations',[(r['operation'],r['before'],r['after']) for r in records])
