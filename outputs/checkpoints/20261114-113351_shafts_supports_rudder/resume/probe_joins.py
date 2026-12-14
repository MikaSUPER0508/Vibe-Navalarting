from pathlib import Path
import json,xml.etree.ElementTree as E
import numpy as np
from native_geometry import mesh,ray_hits
D=Path(__file__).parent;r=E.parse(D/'input.na');ship=r.find('ship')
hullgroup=next(g for g in ship.findall('./partGroups/group') if g.get('name')=='Hull structure');ids=set(map(int,hullgroup.get('ids').split(',')))
tri=[];owner=[]
for e in ship.findall('part'):
 if int(e.get('instanceId')) not in ids:continue
 m=mesh(e)
 if m is None:continue
 v,f=m
 for t in v[f]:
  if t[:,1].min()<-2 and t[:,2].min()<-80:tri.append(t);owner.append(int(e.get('instanceId')))
tri=np.array(tri);out=[]
profiles=json.loads((D/'reference/shaft_profiles.json').read_text('utf-8'))
for name,family in profiles['families'].items():
 s=family['symmetric_positive'];axis=np.array(s['toward_bow_axis']);back=np.array(s['thin_aft_center']);front=np.array(s['thin_front_center']);start=np.array(s['bare_shaft_end_at_screw_plane'])
 for side in [-1,1]:
  mirror=np.array([side,1,1]);a=start*mirror;di=axis*mirror
  hits=ray_hits(a,di,tri)
  thin_front_distance=float(np.dot(front*mirror-a,di))
  out.append(dict(name=name,side=side,shaft_end=a.tolist(),original_thin_front=(front*mirror).tolist(),original_front_distance=thin_front_distance,body_ray_hits=hits[(hits>0)&(hits<50)].tolist(),nearest_body_entry=(a+hits[0]*di).tolist() if len(hits) else None))
(D/'join_probe.json').write_text(json.dumps(out,indent=2),'utf-8');print(json.dumps(out,indent=2))
