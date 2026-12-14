from pathlib import Path
import sys,json,collections,xml.etree.ElementTree as E
import numpy as np
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sys.path.insert(0,str(R/'work/tools'));from native_io import read701,F,volume,digest
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs');from shapely.geometry import MultiPoint,LineString;from shapely.ops import unary_union
s=json.loads((D/'summary.json').read_text('utf8'));ps={p['instanceId']:p for p in json.loads((D/'parts.json').read_text('utf8'))};nodes={int(e.get('instanceId')):e for e in E.parse(s['file']).findall('./ship/part')};records=json.loads((D/'planar_rebuild.json').read_text('utf8'));newids={i for r in records for i in r['new_ids']};dev=0;minimum=1e99;wedges=[]
for i in newids:
 v=read701(nodes[i]);minimum=min(minimum,volume(v))
 for t in v[F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);ln=np.linalg.norm(n)
  if ln>1e-10:dev=max(dev,float(((v-t[0])@(n/ln)).max()))
 if len(np.unique(v,axis=0))<8:wedges.append(dict(id=i,category=ps[i]['category'],bounds=[v.min(0).tolist(),v.max(0).tolist()]))
flat=[]
for r in records:
 if r['operation']!='whole_vertical_solid':continue
 polys={i:MultiPoint(read701(nodes[i])[:,[0,2]]).convex_hull for i in r['new_ids']};outline=unary_union(list(polys.values())).boundary;planes=[]
 for i,p in polys.items():
  q=np.array(p.exterior.coords[:-1])
  for a,b in zip(q,np.roll(q,-1,axis=0)):
   edge=LineString([a,b]);portion=edge.intersection(outline.buffer(.000015,cap_style=2))
   if portion.length<edge.length*.9 or edge.length<.001:continue
   tangent=(b-a)/np.linalg.norm(b-a);n=np.array([-tangent[1],tangent[0]]);n*=1 if n[np.argmax(abs(n))]>0 else -1;d=float(a@n);p0=next((g for g in planes if np.dot(g['normal'],n)>.999999 and abs(g['distance']-d)<.0001),None)
   if p0 is None:p0=dict(normal=n.tolist(),distance=d,part_ids=set());planes.append(p0)
   p0['part_ids'].add(i)
 flat.append(dict(category=r['category'],source_count=r['before'],new_solids=r['after'],maximum_solids_per_straight_exterior_plane=max([len(g['part_ids']) for g in planes],default=0),planes=[dict(**{k:v for k,v in p.items() if k!='part_ids'},part_ids=sorted(p['part_ids'])) for p in planes]))
report=dict(sha256=s['sha256'],passed=dev<.0001 and minimum>0,new_native_F_maximum_deviation_m=dev,new_native_F_minimum_volume_m3=minimum,monolithic_exterior_plane_groups=flat,new_irregular_remainder_wedges=wedges,interpretation='Straight wall planes are whole faces of solid quads/prisms. Retained source curved facets and true interior/floor irregular remainders are not treated as arbitrary triangle exterior-wall patches.',game_runtime_test=False)
(D/'geometry_proof.json').write_text(json.dumps(report,indent=2),'utf8');print('passed',report['passed'],'deviation',dev,'wedges',collections.Counter(w['category'] for w in wedges));print('planes',[(r['category'],r['maximum_solids_per_straight_exterior_plane']) for r in flat])
