from pathlib import Path
import sys,json,hashlib,collections,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).parents[2]/'tools'))
import native_io as N
D=Path(__file__).parent;P=D.parent
root=E.parse(P/'candidate.na');parts={int(e.get('instanceId')):e for e in root.findall('./ship/part')};members=collections.defaultdict(list)
for j,g in enumerate(root.findall('./ship/partGroups/group')):
 for i in g.get('ids','').split(','):
  if i:members[int(i)].append(j)
def structure(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(structure(c) for c in e)
def key(i):
 e=parts[i]
 return (tuple(members[i]),tuple(sorted((k,v) for k,v in e.attrib.items() if k not in ['instanceId'])),tuple(structure(c) for c in e if c.tag not in ['vertexData','position','rotation','scale']))
def footprint(v):
 v=np.round(v,5)
 ys=np.unique(np.round(v[:,1],5));assert len(ys)==2
 bottom=np.unique(v[abs(v[:,1]-ys[0])<1e-8][:,[0,2]],axis=0);top=np.unique(v[abs(v[:,1]-ys[1])<1e-8][:,[0,2]],axis=0)
 assert np.array_equal(bottom,top)
 return bottom,ys
items=[]
for kept,remove in [(2865,2909),(2868,2911),(2869,2912)]:
 a=N.read701(parts[kept]);b=N.read701(parts[remove]);fa,ya=footprint(a);fb,yb=footprint(b);assert np.array_equal(fa,fb);assert key(kept)==key(remove)
 lo=min(ya[0],yb[0]);hi=max(ya[1],yb[1]);assert min(ya[1],yb[1])>=max(ya[0],yb[0])
 v=a.copy();v[abs(a[:,1]-ya[0])<1e-8,1]=lo;v[abs(a[:,1]-ya[1])<1e-8,1]=hi
 assert len(v)==8 and len(np.unique(v,axis=0)) in [6,8]
 error=0.
 for t in v[N.F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length>1e-12:error=max(error,float(((v-t[0])@(n/length)).max()))
 area=ConvexHull(fa).volume;union=area*(hi-lo);vol=N.volume(v)
 assert error<=1e-8 and abs(vol-union)<1e-8
 items.append(dict(kept=kept,remove=remove,new_vertices=v.tolist(),proof=dict(same_complete_non_geometric_key=True,groups=members[kept],color=parts[kept].find('color').attrib,same_bottom_top_and_cross_part_xz_footprint=True,xz_footprint=fa.tolist(),first_y_interval=ya.tolist(),second_y_interval=yb.tolist(),overlap_height_m=float(min(ya[1],yb[1])-max(ya[0],yb[0])),union_y_interval=[float(lo),float(hi)],footprint_area_m2=float(area),native_F_volume_m3=float(vol),expected_exact_union_volume_m3=float(union),volume_error_m3=float(abs(vol-union)),maximum_actual_F_convex_error_m=float(error),exterior_preserved_by_same_footprint_interval_union=True)))
report=dict(candidate_sha256=hashlib.sha256((P/'candidate.na').read_bytes()).hexdigest(),items=items,saving=len(items),passed=True)
(D/'overlap_prisms.json').write_text(json.dumps(report,indent=2),'utf-8');print(json.dumps(report,indent=2))
