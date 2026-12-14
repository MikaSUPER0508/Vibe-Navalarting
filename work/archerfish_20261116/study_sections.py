from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np,trimesh
from shapely.geometry import MultiLineString
d=np.load(D/'components.npz');tri=d['triangles'][d['components']==834]
v,f=np.unique(tri.reshape(-1,3),axis=0,return_inverse=True);m=trimesh.Trimesh(v,f.reshape(-1,3),process=False)
np.savez_compressed(D/'hull_source.npz',v=v,f=f.reshape(-1,3))
rows=[]
for z in [-47.47,-47,-46,-45,-44,-42,-40,-36,-30,-20,0,10,20,30,36,40,42,44,45,46,47,47.4]:
    seg=trimesh.intersections.mesh_plane(m,[0,0,1],[0,0,z])
    pts=seg.reshape(-1,3);xy=pts[:,:2];hull=MultiLineString(seg[:,:,:2].tolist()).convex_hull
    row=dict(z=z,bounds=[pts.min(0).tolist(),pts.max(0).tolist()],section_hull=list(hull.exterior.coords),segments=len(seg))
    rows.append(row)
    print('Z',z,'bounds',np.round([pts.min(0),pts.max(0)],4),'outline',np.round(np.array(hull.exterior.coords),3).tolist())
(D/'section_study.json').write_text(json.dumps(rows,indent=2),'utf-8')
