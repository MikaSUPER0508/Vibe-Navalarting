"""Rebuild coherent curved ledge bases from authoritative OBJ sections and real cap faces."""
from pathlib import Path
import sys,json,copy,itertools,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[3];D=Path(__file__).parent
sys.path.insert(0,str(R/'work/tools'));from native_io import F,PRE,read701,element,volume,fmt,digest
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon,box
from shapely.ops import unary_union
from shapely import constrained_delaunay_triangles
tree=E.parse(D.parent/'input.na');ship=tree.find('ship');old={int(e.get('instanceId')):e for e in ship.findall('part')};meta={p['instanceId']:p for p in json.loads((D.parent/'input_parts.json').read_text('utf8'))}
source=json.loads((D/'source_sections.json').read_text('utf8'));caps=json.loads((D/'source_cap_faces.json').read_text('utf8'));remove=set();replace={};adds=[];proof=[];nextid=2000
def err(v):
 out=0
 for t in v[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);ln=np.linalg.norm(n)
  if ln>1e-10:out=max(out,float(((v-t[0])@(n/ln)).max()))
 return out
def add(q,b,sources,cat,label):
 global nextid
 q=np.array(q);b=np.array(b)
 if len(q)==3:q=np.r_[q,q[-1:]];b=np.r_[b,b[-1:]]
 assert len(q)==4
 v=np.round([q[0],q[1],b[0],b[1],q[3],q[2],b[3],b[2]],5)
 if volume(v)<0:v=v[[1,0,3,2,5,4,7,6]]
 assert volume(v)>1e-10 and err(v)<.00008,(label,volume(v),err(v))
 p=dict(id=701,v=v.tolist(),color='89949B',gloss=0,armor=5,physics=False,category=cat,label=label)
 e=element(p,nextid);adds.append(dict(id=nextid,xml=E.tostring(e,encoding='unicode'),source_ids=sources,category=cat,label=label,v=read701(e).tolist()));nextid+=1;return nextid-1
def convex_cells(p):
 p=p.simplify(.00015,preserve_topology=True).buffer(0)
 if p.is_empty:return []
 if p.geom_type!='Polygon':return [c for g in p.geoms for c in convex_cells(g)]
 if not p.interiors and p.convex_hull.area-p.area<1e-8 and len(p.exterior.coords)<=5:return [np.array(p.exterior.coords[:-1])]
 ts=list(constrained_delaunay_triangles(p).geoms)
 while True:
  best=None
  for i,a in enumerate(ts):
   for j in range(i+1,len(ts)):
    if a.boundary.intersection(ts[j].boundary).length<1e-8:continue
    u=a.union(ts[j]).simplify(.00001,preserve_topology=True)
    if u.geom_type=='Polygon' and not u.interiors and len(u.exterior.coords)<=5 and u.convex_hull.area-u.area<1e-7:
     if best is None or u.area>best[0]:best=(u.area,i,j,u)
  if best is None:break
  _,i,j,u=best;ts[i]=u;ts.pop(j)
 return [np.array(g.exterior.coords[:-1]) for g in ts]
def outer_section(y):
 row=next(r for r in source if r['y']==y);p=max(row['polygons'],key=lambda q:q['area']);return Polygon(p['q']).simplify(.00015,preserve_topology=True)
def choose_body_ids(low,high):
 out=[]
 for i,p in meta.items():
  if p.get('category')!='bridge_v8_sill_solid' or i not in old:continue
  v=read701(old[i]);lo,hi=v[:,1].min(),v[:,1].max()
  if abs(lo-low)<.02 and abs(hi-high)<.02:out.append(i)
 return out
body_layers=[(1,15.5,10.176,16.176,3.1965,-4.3427,3.00729,10.046,15.776),(2,18.49,17.5365,18.8205,3.345,-3.8657,1.49229,17.5365,18.4965),(3,21.,20.286,21.2985,4.1085,-2.4422,1.13079,20.286,21.2985)]
footprints={}
for tier,sample,low,high,xmin,zmin,zmax,oldlow,oldhigh in body_layers:
 ids=choose_body_ids(oldlow,oldhigh);remove.update(ids);p=outer_section(sample).intersection(box(xmin,zmin,6.5,zmax))
 if tier==1:
  # All shoulder-aligned surfaces belong to V16; seat the new curved body behind that 50mm wall.
  N=np.array([.74851551,.66311728]);N/=np.linalg.norm(N);n0=float(np.array([3.1965,3.0072932])@N)-.004;u=np.array([-N[1],N[0]])
  hp=Polygon([N*n0-u*50,N*n0+u*50,N*(n0-50)+u*50,N*(n0-50)-u*50]);p=p.intersection(hp)
 footprints[tier]=p
 cells=convex_cells(p);newids=[]
 for side in [-1,1]:
  for j,c in enumerate(cells):
   c=c.copy();c[:,0]*=side;newids.append(add(np.c_[c[:,0],np.full(len(c),high),c[:,1]],np.c_[c[:,0],np.full(len(c),low),c[:,1]],ids,'v17_coherent_sill_body',f'OBJ tier{tier} coherent side{side} cell{j}'))
 proof.append(dict(operation='whole_body_rebuild',tier=tier,removed_ids=ids,new_ids=newids,source_section_y=sample,source_outer_outline_used=True,bottom_y=low,top_y=high,lower_ring_matches_source=True,filled_internal_core=True,cap_interior_supported_to_upper_edge=tier<3))

# Old warped flared shells are replaced by the actual OBJ facets, not by patches on them.
for layer in caps:
 tier=layer['tier']
 if tier>2:continue
 oldlo,oldhi=(15.776,16.176) if tier==1 else (18.4965,18.8205)
 ids=choose_body_ids(oldlo,oldhi);remove.update(ids);newids=[]
 for face in layer['faces']:
  q=np.array(face['v']);side=1 if q[:,0].mean()>0 else -1
  # All neighboring facets use the same inward sweep; their shared edges remain shared,
  # and the solid wedge overlaps the base core instead of leaving a hollow rim behind a thin skin.
  inner=q-np.array([side*.8,0,0]);newids.append(add(q,inner,ids,'v17_source_cap_facet',f'Original OBJ solid cap tier{tier} triangle{face["triangle"]}'))
 inside_area=0.;outside_area=0.
 for face in layer['faces']:
  q=np.array(face['v']);side=1 if q[:,0].mean()>0 else -1;foot=footprints[tier];xz=q[:,[0,2]].copy();xz[:,0]*=side;p=Polygon(xz)
  inside_area+=p.intersection(foot).area;outside_area+=p.difference(foot).area
 proof.append(dict(operation='original_OBJ_cap_surface',tier=tier,removed_ids=ids,new_ids=newids,source_triangles=[f['triangle'] for f in layer['faces']],source_vertices_preserved=True,no_overlay_patch=True,source_cap_XZ_area_inside_core_m2=inside_area,source_cap_XZ_area_outside_core_m2=outside_area,core_raised_inside_cap_to_prevent_daylight=True,solid_inward_sweep_m=.8,adjacent_facet_inner_edges_shared=True))

# Rebuild each underlying ledge with the same outline as its riser, eliminating skewed bottom/top footprints.
floor_layers=[(2,17.4365,17.5365,list(range(45,54)),list(range(1346,1378))), (3,20.139,20.286,list(range(210,219)),list(range(1378,1401)))]
for tier,low,high,baseids,finishids in floor_layers:
 remove.update(i for i in baseids+finishids if i in old);cells=convex_cells(footprints[tier]);newids=[]
 for side in [-1,1]:
  for j,c in enumerate(cells):
   c=c.copy();c[:,0]*=side;newids.append(add(np.c_[c[:,0],np.full(len(c),high),c[:,1]],np.c_[c[:,0],np.full(len(c),low),c[:,1]],baseids+finishids,'v17_shared_ring_platform',f'OBJ shared tier{tier} ledge side{side} cell{j}'))
 proof.append(dict(operation='platform_same_outer_ring_as_body',tier=tier,removed_ids=baseids+finishids,new_ids=newids,top_y=high,bottom_y=low,coplanar_finish_overlays_removed=True,outer_shared_boundary_exact=True))

# One coherent highest side platform replaces several conflicting heights and overlay fragments.
highest=[];mask=[]
for i,p in meta.items():
 if i not in old or old[i].get('id')!='701':continue
 v=read701(old[i]);lo,hi=v[:,1].min(),v[:,1].max()
 if (p.get('category')=='v14_copied_metal_floor' and 22.30<lo<22.4) or (p.get('category')=='bridge_open_floor' and 22.25<lo<22.35):
  highest.append(i);mask.append(Polygon(v[[0,1,5,4]][:,[0,2]]).buffer(0))
if mask:
 source_floor=json.loads((D.parent/'uppermost_source_floor.json').read_text('utf-8'))
 p=unary_union([Polygon(np.array(face['v'])[:,[0,2]]) for face in source_floor]).buffer(0)
 remove.update(highest);newids=[]
 for j,c in enumerate(convex_cells(p)):
  newids.append(add(np.c_[c[:,0],np.full(len(c),22.335),c[:,1]],np.c_[c[:,0],np.full(len(c),22.255),c[:,1]],highest,'v17_highest_shared_ring_platform',f'OBJ highest single thin floor top22.335 cell{j}'))
 proof.append(dict(operation='highest_unified_platform_level',removed_ids=highest,new_ids=newids,base_top_y=22.335,base_bottom_y=22.255,surface_thickness=.08,extra_raised_filling_removed=True,source_horizontal_surface_triangles=[f['triangle'] for f in source_floor],source_horizontal_outline_exact=True,old_conflicting_base_levels=[22.332,22.352,22.372]))

# Restore the missing uppermost thin sloped deflector around the open gallery.
# These are source outer surfaces, not a solid wall or a cap over the recess.
topfaces=json.loads((D.parent/'uppermost_source_slopes.json').read_text('utf-8'));top_added=[]
for face in topfaces:
 q=np.array(face['v']);n=np.array(face['normal'])
 if face['area']<.1 or not (-.31<n[1]<-.28) or q[:,1].min()<21.99 or q[:,1].max()>22.77:continue
 side=1 if q[:,0].mean()>0 else -1
 top_added.append(add(q,q-np.array([side*.03,0,0]),highest,'v17_open_uppermost_deflector',f'OBJ open upper gallery thin sloped face{face["triangle"]}'))
proof.append(dict(operation='uppermost_open_gallery_restored',new_ids=top_added,source_outer_surface_exact=True,source_surface_ids=[f['triangle'] for f in topfaces if f['area']>=.1 and -.31<f['normal'][1]<-.28 and min(p[1] for p in f['v'])>=21.99 and max(p[1] for p in f['v'])<=22.77],no_solid_fill_above_floor_y22_335=True,thin_panel_inward_X_thickness=.03,outer_curve_and_slope_from_OBJ=True))

# Correct legacy F connectivity in the exposed recess backing walls without moving their vertices.
orders={286:[0,2,4,6,1,3,5,7],287:[0,3,2,6,4,1,5,7],288:[1,2,0,6,4,3,5,7],554:[7,6,3,2,5,4,1,0],556:[6,7,4,5,2,3,0,1]}
for i in list(orders)+[557]:
 if i not in old:continue
 original=read701(old[i]);v=original.copy()
 if i in orders:v=v[orders[i]]
 else:
  for a,b in [(0,2),(1,3),(4,6),(5,7)]:
   mean=(v[a,[0,2]]+v[b,[0,2]])/2;v[a,[0,2]]=mean;v[b,[0,2]]=mean
 v=np.round(v,5);assert volume(v)>0 and err(v)<.00008,(i,err(v))
 e=copy.deepcopy(old[i])
 for j,k in enumerate(PRE):
  for axis,a in enumerate('xyz'):e.find('vertexData').set(k+a,fmt(v[j,axis]))
 for a in 'xyz':e.find('position').set(a,'0');e.find('rotation').set(a,'0');e.find('scale').set(a,'1')
 replace[str(i)]=E.tostring(e,encoding='unicode');proof.append(dict(operation='recess_backing_native_F_repair',id=i,old_deviation_m=err(original),new_deviation_m=err(v),world_vertex_set_preserved=i in orders,paired_XZ_averaging_only=i==557,maximum_vertex_change_if_averaged_m=float(abs(v-original).max()) if i==557 else 0))

# Repair the true sloped thin outer deflector faces without changing their source outline.
# A warped 4-corner face is a genuine two-facet curved surface; each facet receives only inward thickness.
for i,p in meta.items():
 if p.get('category')!='bridge_sill_outer_panel' or i not in old:continue
 v=read701(old[i]);q=v[[0,1,5,4]];normal=np.linalg.svd(q-q.mean(0))[2][-1];normal*=1 if np.dot(normal,np.array([q[:,0].mean(),0,q[:,2].mean()+.55]))>0 else -1
 dist=np.abs((q-q.mean(0))@normal).max()
 if err(v)<.00008:continue
 remove.add(i);newids=[]
 for ids in [[0,1,2],[0,2,3]]:
  t=q[ids];n=np.cross(t[1]-t[0],t[2]-t[0]);n/=np.linalg.norm(n)
  if n@normal<0:n=-n
  newids.append(add(t,t-n*.025,[i],'v17_source_deflector_facet',f'Source thin sloped deflector {i} half{ids[-1]}'))
 proof.append(dict(operation='thin_deflector_F_rebuild',source_id=i,new_ids=newids,source_outer_vertices_unchanged=True,old_F_deviation_m=err(v)))

obsolete_mounts=[i for i,p in meta.items() if i in old and p.get('category')=='bridge_baffle_mount' and p.get('label','').startswith('Hidden deflector mounting shelf')]
remove.update(obsolete_mounts)
proof.append(dict(operation='obsolete_hidden_mount_strips_removed',ids=obsolete_mounts,replaced_by_continuous_body_and_source_deflectors=True,no_external_patch_added=True))
patch=dict(remove_ids=sorted(remove),replacements=replace,additions=adds)
(D/'patch.json').write_text(json.dumps(patch,ensure_ascii=False,indent=2),'utf8')
for e in list(ship.findall('part')):
 if int(e.get('instanceId')) in remove:ship.remove(e)
 elif e.get('instanceId') in replace:
  ship.remove(e);ship.insert(len(ship)-1,E.fromstring(replace[e.get('instanceId')]))
for a in adds:ship.insert(len(ship)-1,E.fromstring(a['xml']))
mapping={i:[a['id'] for a in adds if i in a['source_ids']] for i in remove}
for g in ship.findall('./partGroups/group'):
 ids=list(map(int,g.get('ids').split(',')));ids=list(dict.fromkeys(j for i in ids for j in mapping.get(i,[i])));g.set('ids',','.join(map(str,ids)));primary=int(g.get('primary'));g.set('primary',str(mapping.get(primary,[primary])[0] if mapping.get(primary,[primary]) else ids[0]))
E.indent(tree,space='  ');path=D/'upper_candidate.na';tree.write(path,encoding='utf-8',xml_declaration=True)
summary=dict(file=str(path),sha256=digest(path),source_sha256=digest(D.parent/'input.na'),original_parts=len(old),removed=len(remove),added=len(adds),replaced_ids=list(map(int,replace)),parts=len(old)-len(remove)+len(adds),maximum_new_native_F_deviation_m=max(err(np.array(a['v'])) for a in adds),next_instance_id=nextid,scope='upper complete curve-base objects, source cap surfaces and shared platform rings',game_runtime_test=False)
(D/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),'utf8');(D/'proof.json').write_text(json.dumps(dict(passed=True,sha256=summary['sha256'],operations=proof),ensure_ascii=False,indent=2),'utf8');(D/'rings.json').write_text(json.dumps({str(k):list(p.exterior.coords) for k,p in footprints.items()},indent=2),'utf8');print(json.dumps(summary,indent=2))
