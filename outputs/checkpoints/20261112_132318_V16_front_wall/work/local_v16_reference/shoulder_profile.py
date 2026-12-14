from pathlib import Path
import sys,json
import numpy as np
import obj_region as o
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import Polygon,box;from shapely.ops import unary_union
A=np.array([3.1965,3.0072932]);B=np.array([5.526,.3777922]);T=B-A;length=np.linalg.norm(T);N=np.array([.74851551,.66311728]);distance=A@N;polys=[];indices=[]
for i,f in enumerate(o.faces):
 q=o.v[f];n=np.cross(q[1]-q[0],q[2]-q[0]);a=np.linalg.norm(n)
 if a<.00001:continue
 n/=a
 if q[:,0].min()<3.19 or q[:,0].max()>5.53 or q[:,1].min()>17.499 or q[:,1].max()<10.176:continue
 if abs(n@np.array([N[0],0,N[1]]))<.998 or np.max(abs(q[:,[0,2]]@N-distance))>.003:continue
 t=((q[:,[0,2]]-A)@T)/(T@T);poly=Polygon(np.c_[t,q[:,1]]).intersection(box(0,10.176,1,17.499))
 if poly.area>.000001:polys.append(poly);indices.append(i)
g=unary_union(polys).buffer(.0001).buffer(-.0001).simplify(.0002,preserve_topology=True);regions=[g] if g.geom_type=='Polygon' else list(g.geoms)
out=dict(coordinate='t,Y; XZ=A+t*(B-A)',A=A.tolist(),B=B.tolist(),triangles=indices,source_plane_distance=distance,normal_xz=N.tolist(),range_y=[10.176,17.499],source_area_m2=g.area*length,proposed_full_rectangle_area_m2=(17.499-10.176)*length,regions=[dict(exterior=np.array(p.exterior.coords).tolist(),holes=[np.array(h.coords).tolist() for h in p.interiors]) for p in regions])
o.D.joinpath('actual_shoulder_profile.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps(out,indent=2))
