from pathlib import Path
import sys,json,hashlib,collections,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).parents[2]/'tools'))
import native_io as N
D=Path(__file__).parent;P=D.parent
root=E.parse(P/'candidate.na');parts={int(e.get('instanceId')):e for e in root.findall('./ship/part')}
red=json.loads((P/'reduction.json').read_text('utf-8'));previous=json.loads((D/'report.json').read_text('utf-8'))['contained_same_attribute']
mapping={j:c['kept'] for c in red['components'] for j in c['original_ids']}
membership=collections.defaultdict(list)
for j,g in enumerate(root.findall('./ship/partGroups/group')):
 for i in g.get('ids','').split(','):
  if i:membership[int(i)].append(j)
def structure(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(structure(c) for c in e)
def signature(i):
 e=parts[i]
 return (tuple(membership[i]),tuple(sorted((k,v) for k,v in e.attrib.items() if k not in ['instanceId','id'])),tuple(structure(c) for c in e if c.tag not in ['position','rotation','scale','vertexData']))
cells={}
for i,e in parts.items():
 if e.get('id')!='701':continue
 try:v=N.read701(e);h=ConvexHull(v)
 except Exception:continue
 planes=[];maximum=0
 for t in v[N.F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);l=np.linalg.norm(n)
  if l<1e-12:continue
  n=n/l;b=-t[0]@n;maximum=max(maximum,float((v@n+b).max()));planes.append(np.r_[n,b])
 if maximum>1e-7:continue
 cells[i]=dict(v=v,h=h,planes=np.array(planes),signature=signature(i))
status=[];candidates=[]
for rel in previous:
 inner=mapping.get(rel['inner'],rel['inner']);outer=mapping.get(rel['outer'],rel['outer'])
 record=dict(original_inner=rel['inner'],original_outer=rel['outer'],inner=inner,outer=outer)
 if inner==outer:record['status']='already_unified'
 elif inner not in cells or outer not in cells:record['status']='not_strict_convex'
 elif cells[inner]['signature']!=cells[outer]['signature']:record['status']='metadata_differs'
 else:
  c=cells[inner];d=cells[outer];distance=float((c['v']@d['planes'][:,:3].T+d['planes'][:,3]).max())
  record['maximum_actual_F_halfspace_distance_m']=distance
  record['inner_volume_m3']=c['h'].volume;record['outer_volume_m3']=d['h'].volume
  if distance<=1e-7 and c['h'].volume<d['h'].volume-1e-10:
   record['status']='fully_contained';candidates.append(record)
  else:record['status']='not_contained'
 status.append(record)
# Inspect neighbors only around the original remaining inner roofs/ramp fillers.
seed={mapping.get(r['inner'],r['inner']) for r in previous}
near=[]
for i in seed:
 if i not in cells:continue
 c=cells[i]
 for j,d in cells.items():
  if i==j or c['signature']!=d['signature'] or c['h'].volume>=d['h'].volume-1e-10:continue
  if np.any(c['v'].min(0)<d['v'].min(0)-1e-7) or np.any(c['v'].max(0)>d['v'].max(0)+1e-7):continue
  distance=float((c['v']@d['planes'][:,:3].T+d['planes'][:,3]).max())
  if distance<=1e-7:near.append(dict(inner=i,outer=j,maximum_actual_F_halfspace_distance_m=distance,inner_volume_m3=c['h'].volume,outer_volume_m3=d['h'].volume))
deletable=[]
for i in sorted(set(x['inner'] for x in candidates+near)):
 options=[x for x in candidates+near if x['inner']==i]
 outer=min(options,key=lambda x:x['outer'])['outer'];e=parts[i]
 deletable.append(dict(remove=i,retained_container=outer,groups=membership[i],material=e.find('color').attrib,ignorePhysics=e.get('ignorePhysics','false'),maximum_actual_F_halfspace_distance_m=min(x['maximum_actual_F_halfspace_distance_m'] for x in options),source_ids=[c['original_ids'] for c in red['components'] if c['kept']==i] or [[i]]))
report=dict(candidate_sha256=hashlib.sha256((P/'candidate.na').read_bytes()).hexdigest(),mapped_previous_relationships=status,neighbor_containment_relations=near,deletable=deletable,delete_ids=[x['remove'] for x in deletable],saving=len(deletable),strict_actual_F_halfspace_tolerance_m=1e-7,waterline_or_deck_groups_removed=any(any(g in [1,3] for g in x['groups']) for x in deletable),unknown75_touched=False)
(D/'current_contained.json').write_text(json.dumps(report,indent=2),'utf-8')
print(json.dumps(report,indent=2))
