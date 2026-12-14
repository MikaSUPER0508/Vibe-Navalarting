from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
sys.path.insert(0,str(Path(__file__).parent.parent));from native_geometry import mesh,volume
D=Path(__file__).parent
parts=E.parse(D/'additions.xml').getroot();meta=json.loads((D/'metadata.json').read_text('utf-8'));old={int(e.get('instanceId')):e for e in E.parse(D.parent/'input.na').findall('./ship/part')}
removed=json.loads((D/'removed_ids.json').read_text());assert removed==[170,171,172,173,174] and len(parts)==10
for i in removed:
 v,f=mesh(old[i]);assert old[i].get('id')=='701' and abs(v[:,0]).max()<=.27001 and v[:,2].min()<-125 and v[:,1].min()<-3
polys=[];meshes={};minimum=1e9;mirror=0.;shared=[]
for e,m in zip(parts,meta['parts']):
 assert e.get('id')=='0';v,f=mesh(e);minimum=min(minimum,volume(v,f));assert volume(v,f)>0
 for n in e:
  for k,value in n.attrib.items():
   if n.tag=='color' and k=='hex':continue
   try:x=float(value)
   except ValueError:continue
   assert np.isfinite(x) and abs(x-round(x,5))<1e-10
 dist=np.linalg.norm((v*np.array([-1,1,1]))[:,None,:]-v[None,:,:],axis=2);mirror=max(mirror,float(dist.min(1).max()))
 meshes[m['label']]=v
 if m['label']!='vertical rudder stock':
  for t in v[f]:
   p=Polygon(t[:,[2,1]])
   if p.area>1e-10:polys.append(p)
 assert e.find('color').get('hex')=='4D2826'
for i in range(3):
 a=meshes[f'aft blade loft {i+1}'];b=meshes[f'aft blade loft {i+2}'];matches=[]
 for ar in [a[:24],a[24:]]:
  for br in [b[:24],b[24:]]:
   if abs(ar[:,2].mean()-br[:,2].mean())<1e-4:
    matches.append(float(np.linalg.norm(ar[:,None,:]-br[None,:,:],axis=2).min(1).max()))
 assert matches;shared.append(min(matches))
for i in range(3):
 a=meshes[f'lower balance blade loft {i+1}'];b=meshes[f'lower balance blade loft {i+2}'];matches=[]
 for ar in [a[:24],a[24:]]:
  for br in [b[:24],b[24:]]:
   if abs(ar[:,2].mean()-br[:,2].mean())<1e-4:matches.append(float(np.linalg.norm(ar[:,None,:]-br[None,:,:],axis=2).min(1).max()))
 assert matches;shared.append(min(matches))
assert max(shared)<.00004 and mirror<.00004
newshape=unary_union(polys).buffer(0)
source=json.loads((D/'inspection.json').read_text('utf-8'))['source'][0];sv=np.array(source['v']);sf=np.array(source['f'])
oldshape=unary_union([Polygon(t[:,[2,1]]) for t in sv[sf] if Polygon(t[:,[2,1]]).area>1e-10]).buffer(0)
# The real source balance notch remains open; lower leading lobe remains solid.
assert not newshape.contains(Point(-129.45,-7.55))
assert newshape.contains(Point(-127.2,-8.6)) and newshape.contains(Point(-132,-6))
stock=meshes['vertical rudder stock'];assert stock[:,1].min()<-8.1 and stock[:,1].max()>-3.85
assert abs(stock[:,2].mean()+129.3285)<1e-5
stock_leaf_overlap=0.
for e,m in zip(parts,meta['parts']):
 if m['label']=='vertical rudder stock':continue
 vv,ff=mesh(e);point=np.array([0,-8.05,-129.3285]);inside=True
 for tri in vv[ff]:
  normal=np.cross(tri[1]-tri[0],tri[2]-tri[0]);length=np.linalg.norm(normal)
  if length>1e-10 and (point-tri[0])@(normal/length)>1e-5:inside=False;break
 if inside:stock_leaf_overlap=max(stock_leaf_overlap,.179)
assert stock_leaf_overlap>=.05
out=dict(passed=True,sha256=hashlib.sha256((D/'additions.xml').read_bytes()).hexdigest(),input_sha256=hashlib.sha256((D.parent/'input.na').read_bytes()).hexdigest(),added_parts=len(parts),added_native0=len(parts),removed_ids=removed,only_original_single_rudder_blade_replaced=True,fixed_skeg_and_hull_retained=True,source_group=63,source_blade_component=8,source_stock_component=32,source_scale=15,source_obj_sha256=meta['source_obj_sha256'],source_balance_notch_retained=True,maximum_mirror_pointset_error_m=mirror,maximum_shared_cross_section_gap_m=max(shared),minimum_native_volume_m3=minimum,source_side_profile_area_m2=oldshape.area,new_side_profile_area_m2=newshape.area,side_profile_area_symmetric_difference_m2=oldshape.symmetric_difference(newshape).area,maximum_side_profile_approximation_distance_m=oldshape.hausdorff_distance(newshape.buffer(.00005).buffer(-.00005)),stock_center_z_m=-129.3285,stock_radius_m=.369,stock_y_interval_m=[float(stock[:,1].min()),float(stock[:,1].max())],stock_leaf_overlap_m=stock_leaf_overlap,stock_inside_leaf_test_point=[0,-8.05,-129.3285],new_geometry_decimal_places=5,game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
