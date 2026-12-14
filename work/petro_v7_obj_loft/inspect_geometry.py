from pathlib import Path
import sys,json,collections,xml.etree.ElementTree as E
import numpy as np
D=Path(__file__).parent;sys.path.insert(0,str(D.parent/'shaft_20261114'));from native_geometry import mesh
root=E.parse(D/'input.na');old={p['instanceId']:p for p in json.loads((D.parent/'petro_v6_yellow_repair'/'parts.json').read_text('utf8'))};groups={int(i):g.get('name') for g in root.findall('./ship/partGroups/group') for i in g.get('ids').split(',') if i};res=[]
for e in root.findall('./ship/part'):
 i=int(e.get('instanceId'))
 if i in old:continue
 m=mesh(e)
 if m is None:continue
 v,f=m;lo=v.min(0);hi=v.max(0)
 if hi[1]<8 and abs(v[:,0]).min()<16 and hi[2]-lo[2]>10:
  res.append(dict(id=i,type=e.get('id'),group=groups.get(i),color=e.find('color').attrib,bounds=[lo.tolist(),hi.tolist()]))
print(json.dumps(res,indent=2));(D/'protected_low_parts.json').write_text(json.dumps(res,indent=2),'utf8')
from native_geometry import ray_hits
root=E.parse(D/'candidate.na');meta={p['instanceId']:p for p in json.loads((D/'parts.json').read_text('utf8'))}
for origin,direction in [(np.array([0.,100.,0.]),np.array([0.,-1.,0.])),(np.array([0.,100.,-100.]),np.array([0.,-1.,0.])),(np.array([40.,2.5,40.]),np.array([-1.,0.,0.]))]:
 hits=[]
 for e in root.findall('./ship/part'):
  m=mesh(e)
  if m is None:continue
  v,f=m;h=ray_hits(origin,direction,v[f])
  if len(h):
   i=int(e.get('instanceId'));hits.append(dict(distance=float(h[0]),id=i,color=e.find('color').attrib,group=meta.get(i,{}).get('group',groups.get(i)),label=meta.get(i,{}).get('label'),bounds=[v.min(0).tolist(),v.max(0).tolist()]))
 print('Ray',origin,direction,json.dumps(sorted(hits,key=lambda r:r['distance'])[:5],indent=2))
