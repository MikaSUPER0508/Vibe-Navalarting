"""Merge convex native solids only when their union is the same representable solid."""
from pathlib import Path
import sys,copy,json,hashlib,itertools,collections,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull,QhullError
sys.path.insert(0,str(Path(__file__).parents[1]/'tools'))
import native_io as N
D=Path(__file__).parent;TOL=2.5e-5
Q=[[0,1,3,2],[4,5,7,6],[1,5,7,3],[0,2,6,4],[0,4,5,1],[2,3,7,6]]
CUBE={i:set() for i in range(8)}
for q in Q:
 for i,j in zip(q,q[1:]+q[:1]):CUBE[i].add(j);CUBE[j].add(i)
def cube_mapping(graph):
 def visit(mapping):
  if len(mapping)==8:return mapping
  i=max((i for i in CUBE if i not in mapping),key=lambda i:len(CUBE[i]&mapping.keys()))
  for j in graph.keys()-mapping.values():
   if all((k in CUBE[i])==(v in graph[j]) for k,v in mapping.items()):
    result=visit(mapping|{i:j})
    if result is not None:return result
  return None
 return visit({0:0})
root=E.parse(D/'input.na');ship=root.find('ship');original={int(e.get('instanceId')):e for e in ship.findall('part')}
members=collections.defaultdict(list)
for j,g in enumerate(ship.findall('./partGroups/group')):
 for i in g.get('ids','').split(','):
  if i:members[int(i)].append(j)

def structure(n):return n.tag,tuple(sorted(n.attrib.items())),(n.text or '').strip(),tuple(structure(c) for c in n)
def key(e):
 return (tuple(sorted((k,v) for k,v in e.attrib.items() if k!='instanceId')),tuple(structure(c) for c in e if c.tag not in ['vertexData','position','rotation','scale']),tuple(members[int(e.get('instanceId'))]))
def convex(v):
 # Existing nonconvex/twisted native faces are protected, never convexified.
 for f in N.F:
  t=v[f];normal=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(normal)
  if length>1e-10 and np.max((v-t[0])@(normal/length))>TOL:return False
 return N.volume(v)>1e-10
def hull(v):
 try:h=ConvexHull(v)
 except QhullError:return None
 return h
def face_sets(v,h):
 normals=[];faces=[]
 for eq in h.equations:
  if any(np.max(abs(eq-p))<1e-6 for p in normals):continue
  normals.append(eq);faces.append(tuple(np.flatnonzero(abs(v@eq[:3]+eq[3])<2e-6)))
 return faces
def encode(v):
 h=hull(v)
 if h is None:return None
 v=v[h.vertices];h=hull(v)
 if len(v)==8:
  faces=face_sets(v,h)
  if len(faces)!=6 or any(len(f)!=4 for f in faces):return None
  graph={i:set() for i in range(8)}
  for i,j in itertools.combinations(range(8),2):
   if sum(i in f and j in f for f in faces)==2:graph[i].add(j);graph[j].add(i)
  mapping=cube_mapping(graph)
  if mapping is None:return None
  result=v[[mapping[i] for i in range(8)]]
 elif len(v)==6:
  faces=face_sets(v,h);tris=[f for f in faces if len(f)==3]
  if len(faces)!=5 or len(tris)!=2:return None
  a=list(tris[0]);b=list(tris[1]);result=None
  for perm in itertools.permutations(b):
   p=v[[a[0],a[1],a[2],a[2],perm[0],perm[1],perm[2],perm[2]]]
   if N.volume(p)<0:p=p[[1,0,3,2,5,4,7,6]]
   if convex(p) and abs(N.volume(p)-h.volume)<max(1e-9,h.volume*1e-8):result=p;break
  if result is None:return None
 elif len(v)==4:
  result=v[[0,1,2,2,3,3,3,3]]
 else:return None
 if N.volume(result)<0:result=result[[1,0,3,2,5,4,7,6]]
 if not convex(result):return None
 return result

cells={};protected=[]
for i,e in original.items():
 if e.get('id')!='701':protected.append(i);continue
 try:v=N.read701(e)
 except AssertionError:protected.append(i);continue
 if not convex(v):protected.append(i);continue
 h=hull(v)
 if h is None:protected.append(i);continue
 cells[i]=dict(v=v,points=np.unique(np.round(v,5),axis=0),key=key(e),ids=[i],volume=h.volume)
initial_eligible=len(cells);operations=[]

# Same convex solid, including reversed vertex layouts. Do not touch dissimilar
# material/physics/group membership even when coincident.
dups={}
for i,c in list(cells.items()):
 k=(c['key'],tuple(map(tuple,c['points'])))
 if k in dups:
  keep=dups[k];cells[keep]['ids']+=c['ids'];operations.append(dict(kind='duplicate',kept=keep,removed=i));del cells[i]
 else:dups[k]=i

def candidates():
 at=collections.defaultdict(set)
 for i,c in cells.items():
  for p in c['points']:at[tuple(np.round(p,4))].add(i)
 common=collections.Counter()
 for ids in at.values():
  for pair in itertools.combinations(sorted(ids),2):common[pair]+=1
 return [pair for pair,n in common.items() if n>=3 and cells[pair[0]]['key']==cells[pair[1]]['key']]

def try_merge(a,b):
 va,vb=a['v'],b['v'];ha,hb=hull(va),hull(vb)
 # Require an actual shared separating face: no overlapping volumes or
 # non-touching neighboring solids accepted by a volume-only test.
 separator=False
 for eq in ha.equations:
  da=va@eq[:3]+eq[3];db=vb@eq[:3]+eq[3]
  if db.min()>=-TOL and db.max()>TOL:
   shared=np.vstack((va[abs(da)<TOL],vb[abs(db)<TOL]))
   if len(shared)>=3 and np.linalg.matrix_rank(shared-shared.mean(0),tol=1e-5)>=2:
    separator=True;break
 if not separator:return None
 points=np.unique(np.round(np.vstack((va,vb)),5),axis=0);h=hull(points)
 if h is None:return None
 # Tight volume identity before serialization; a real curved corner cannot
 # pass by simply replacing its pieces with their convex envelope.
 delta=h.volume-ha.volume-hb.volume
 if abs(delta)>max(2e-7,(ha.area+hb.area)*2e-6):return None
 newv=encode(points)
 if newv is None:return None
 # Every candidate face must be fully covered by the original union. A
 # regular barycentric lattice also rejects tiny holes/sliced-off corners.
 gap=0.
 for f in N.F:
  t=newv[f]
  if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))<1e-12:continue
  samples=np.array([(t[0]*i+t[1]*j+t[2]*(6-i-j))/6 for i in range(7) for j in range(7-i)])
  da=np.max(samples@ha.equations[:,:3].T+ha.equations[:,3],axis=1)
  db=np.max(samples@hb.equations[:,:3].T+hb.equations[:,3],axis=1)
  gap=max(gap,float(np.max(np.minimum(da,db))))
 if gap>TOL:return None
 return newv,dict(volume_delta_m3=float(delta),maximum_surface_union_deviation_m=gap)

rounds=0
while True:
 rounds+=1;merged=0
 for i,j in sorted(candidates()):
  if i not in cells or j not in cells:continue
  a,b=cells[i],cells[j];result=try_merge(a,b)
  if result is None:continue
  v,proof=result
  cells[i]=dict(v=v,points=np.unique(v,axis=0),key=a['key'],ids=a['ids']+b['ids'],volume=N.volume(v))
  del cells[j];operations.append(dict(kind='union',kept=i,removed=j,**proof));merged+=1
 print(f'round {rounds}: merged {merged}, eligible {len(cells)}',flush=True)
 if not merged:break

removed=set();replacements={};mapping={}
for i,c in cells.items():
 for sid in c['ids']:mapping[sid]=i
 if len(c['ids'])==1:continue
 removed.update(set(c['ids'])-{i})
 # A duplicate-only retained solid needs no coordinate/material rewrite.
 if not any(op['kind']=='union' and op['kept'] in c['ids'] for op in operations):continue
 e=copy.deepcopy(original[i]);v=np.round(c['v'],5);center=np.round(v.mean(0),5);local=np.round(v-center,5)
 e.find('vertexData').attrib={k+ax:N.fmt(local[j,t]) for j,k in enumerate(N.PRE) for t,ax in enumerate('xyz')}|{'sym':'None'}
 e.find('position').attrib={ax:N.fmt(center[t]) for t,ax in enumerate('xyz')}
 e.find('rotation').attrib={ax:'0' for ax in 'xyz'};e.find('scale').attrib={ax:'1' for ax in 'xyz'}
 assert convex(N.read701(e));replacements[i]=e
for e in list(ship.findall('part')):
 i=int(e.get('instanceId'))
 if i in removed:ship.remove(e)
 elif i in replacements:
  index=list(ship).index(e);ship.remove(e);ship.insert(index,replacements[i])
for g in ship.findall('./partGroups/group'):
 ids=list(dict.fromkeys(mapping.get(int(i),int(i)) for i in g.get('ids').split(',') if i))
 g.set('ids',','.join(map(str,ids)));g.set('primary',str(mapping.get(int(g.get('primary')),int(g.get('primary')))))
ship.set('alwaysgeneratenewthumbnail','True')
root.write(D/'candidate.na',encoding='utf-8',xml_declaration=True)
report=dict(input_parts=len(original),output_parts=len(ship.findall('part')),saved=len(removed),input_sha256=hashlib.sha256((D/'input.na').read_bytes()).hexdigest(),sha256=hashlib.sha256((D/'candidate.na').read_bytes()).hexdigest(),eligible_convex_701=initial_eligible,protected_other_or_nonconvex=len(protected),rewritten=len(replacements),rounds=rounds,duplicates=sum(o['kind']=='duplicate' for o in operations),unions=sum(o['kind']=='union' for o in operations),operations=operations,components=[dict(kept=i,original_ids=c['ids']) for i,c in cells.items() if len(c['ids'])>1],protected_ids=protected)
(D/'reduction.json').write_text(json.dumps(report,indent=2),'utf-8')
print(json.dumps({k:v for k,v in report.items() if k not in ['operations','components','protected_ids']},indent=2))
