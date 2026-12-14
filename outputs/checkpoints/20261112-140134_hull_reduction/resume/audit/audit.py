from pathlib import Path
import sys,json,collections,itertools,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull
D=Path(__file__).parent;P=D.parent
sys.path.insert(0,str(P.parent/'tools'))
import native_io as N
tree=E.parse(P/'input.na');parts={int(e.get('instanceId')):e for e in tree.findall('./ship/part')}
inventory=json.loads((P/'inventory.json').read_text('utf-8'));meta={p['i']:p for p in inventory}
def signature(i):
 e=parts[i]
 return (tuple(meta[i]['groups']),tuple(sorted((k,v) for k,v in e.attrib.items() if k not in ['instanceId','id'])),tuple((c.tag,tuple(sorted(c.attrib.items())),c.text) for c in e if c.tag not in ['position','rotation','scale','vertexData']))
valid={};duplicates=collections.defaultdict(list);convex_bad=[]
for i,e in parts.items():
 if e.get('id')!='701' or meta[i].get('rotated'):continue
 v=np.round(N.read701(e),5);u=np.unique(v,axis=0);sig=signature(i);duplicates[(sig,tuple(map(tuple,u)))].append(i)
 try:h=ConvexHull(u)
 except Exception:continue
 vol=abs(N.volume(v))
 if abs(h.volume-vol)>max(1e-8,h.volume*1e-7):convex_bad.append(i);continue
 valid[i]=(u,h,sig)
exact=[ids for ids in duplicates.values() if len(ids)>1]
face_index=collections.defaultdict(set)
for i,(u,h,sig) in valid.items():
 # At least three coincident world vertices are necessary for a full-face join.
 for tri in itertools.combinations(map(tuple,u),3):
  p=np.array(tri)
  if np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))>1e-8:face_index[(sig,tri)].add(i)
candidates=set()
for ids in face_index.values():
 if len(ids)>1:
  for a,b in itertools.combinations(sorted(ids),2):candidates.add((a,b))
merge=[]
for a,b in sorted(candidates):
 u,h,sig=valid[a];v,k,_=valid[b];w=np.unique(np.concatenate([u,v]),axis=0)
 hu=ConvexHull(w);expected=h.volume+k.volume
 if len(hu.vertices)>8:continue
 if abs(hu.volume-expected)>max(1e-8,expected*1e-7):continue
 # Require mutual non-overlap (common full face with opposite halfspaces).
 shared=np.array([p for p in map(tuple,u) if p in set(map(tuple,v))])
 ok=False
 for tri in itertools.combinations(shared,3):
  q=np.array(tri);n=np.cross(q[1]-q[0],q[2]-q[0]);norm=np.linalg.norm(n)
  if norm<1e-8:continue
  n=n/norm;da=(u-q[0])@n;db=(v-q[0])@n
  if (da.min()>-1e-6 and db.max()<1e-6) or (da.max()<1e-6 and db.min()>-1e-6):ok=True;break
 if not ok:continue
 merge.append(dict(ids=[a,b],unique_vertices=len(w),hull_vertices=len(hu.vertices),volume_error=abs(hu.volume-expected),group=meta[a]['groups'],color=meta[a]['color']))
# Strict interior containment, same complete metadata, bounding box first.
ids=list(valid);lo=np.array([valid[i][0].min(0) for i in ids]);hi=np.array([valid[i][0].max(0) for i in ids]);contained=[]
for index,i in enumerate(ids):
 u,h,sig=valid[i]
 for jndex in np.flatnonzero(np.all(lo<=lo[index]+1e-7,axis=1)&np.all(hi>=hi[index]-1e-7,axis=1)):
  j=ids[jndex]
  if j==i or valid[j][2]!=sig:continue
  v,k,_=valid[j]
  if k.volume<=h.volume+max(1e-10,h.volume*1e-8):continue
  max_dist=float((u@k.equations[:,:3].T+k.equations[:,3]).max())
  if max_dist<=1e-7:contained.append(dict(inner=i,outer=j,max_distance=max_dist))
report=dict(input_parts=len(parts),convex_eligible=len(valid),convex_rejected=len(convex_bad),exact_duplicate_sets=exact,exact_duplicate_saving=sum(len(x)-1 for x in exact),possible_convex_pair_merges=merge,contained_same_attribute=contained)
(D/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
print(json.dumps({k:v if k not in ['possible_convex_pair_merges','contained_same_attribute'] else len(v) for k,v in report.items()},ensure_ascii=False,indent=2))
print('pair categories',collections.Counter((x['hull_vertices'],tuple(x['group'])) for x in merge))
