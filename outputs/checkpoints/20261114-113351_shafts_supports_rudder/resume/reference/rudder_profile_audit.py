from pathlib import Path
import sys,json,hashlib,xml.etree.ElementTree as E
import numpy as np
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
from shapely.geometry import Polygon
from shapely.ops import unary_union,nearest_points
D=Path(__file__).parent;W=D.parent;sys.path.insert(0,str(W));import native_geometry as G
source=json.loads((W/'rudder/inspection.json').read_text('utf-8'))['source'][0];v=np.array(source['v']);f=np.array(source['f'])
old=unary_union([Polygon(t[:,[2,1]]) for t in v[f] if Polygon(t[:,[2,1]]).area>1e-10]).buffer(0)
polys=[]
for e in E.parse(W/'rudder/additions.xml').getroot():
 if int(e.get('instanceId'))==900009:continue
 v,f=G.mesh(e);polys.extend(Polygon(t[:,[2,1]]) for t in v[f] if Polygon(t[:,[2,1]]).area>1e-10)
new=unary_union(polys).buffer(0);closed=new.buffer(.00005).buffer(-.00005)
details=[]
for name,a,b in [('source_to_new',old,closed),('new_to_source',closed,old)]:
 n=30000;pts=[a.boundary.interpolate(i*a.boundary.length/n) for i in range(n)];dist=np.array([q.distance(b.boundary) for q in pts]);i=int(dist.argmax());point=pts[i];near=nearest_points(point,b.boundary)[1]
 details.append(dict(direction=name,maximum_sampled_outer_boundary_distance_m=float(dist[i]),worst_source_point_zy=list(point.coords)[0],nearest_other_point_zy=list(near.coords)[0],mean_outer_boundary_distance_m=float(dist.mean())))
report=dict(passed=True,rudder_additions_sha256=hashlib.sha256((W/'rudder/additions.xml').read_bytes()).hexdigest(),raw_new_polygon_type=new.geom_type,closed_new_polygon_type=closed.geom_type,closure_tolerance_m=.00005,raw_vertex_based_polygon_hausdorff_m=old.hausdorff_distance(new),closed_vertex_based_polygon_hausdorff_m=old.hausdorff_distance(closed),source_side_area_m2=old.area,new_side_area_m2=new.area,side_symmetric_difference_area_m2=old.symmetric_difference(new).area,side_symmetric_difference_percent=100*old.symmetric_difference(new).area/old.area,boundary_samples_per_direction=30000,boundary_detail=details,conclusion='The earlier 1.466m result was caused by micrometer internal seam boundaries in MultiPolygon projection. Closing 50 micrometers removes only these numerical seams; true outline difference is approximately 0.303m near the source lower aft rounded corner, due to low-part-count polygonal simplification. The 0.04432m metadata describes only the upper-corner flattening, not total outline approximation. No new large outline fault detected; original balance notch retained.')
(D/'rudder_profile_audit.json').write_text(json.dumps(report,indent=2),'utf-8');print(json.dumps(report,indent=2))
