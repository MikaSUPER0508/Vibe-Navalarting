from pathlib import Path
import sys,json,hashlib,collections,xml.etree.ElementTree as E
sys.path.insert(0,'D:/GPT/2026-10-28/navalart-na-3000-vanguard-napoli-prussia/work/pylibs')
import numpy as np
from scipy.spatial import ConvexHull
sys.path.insert(0,str(Path(__file__).parents[2]/'tools'))
import native_io as N
D=Path(__file__).parent;P=D.parent
old={int(e.get('instanceId')):e for e in E.parse(P/'input.na').findall('./ship/part')};new={int(e.get('instanceId')):e for e in E.parse(P/'candidate.na').findall('./ship/part')}
red=json.loads((P/'reduction.json').read_text('utf-8'))
assert hashlib.sha256((P/'candidate.na').read_bytes()).hexdigest()==red['sha256']

def closest(p,t):
 # Exact point-triangle distance using orthogonal projection when inside,
 # otherwise each clamped segment. Degenerate native faces are ignored.
 a,b,c=t;u=b-a;v=c-a;n=np.cross(u,v);nn=n@n
 if nn<1e-22:return np.full(len(p),np.inf)
 d=(p-a)@n/nn;q=p-d[:,None]*n
 uu=u@u;uv=u@v;vv=v@v;w=q-a
 s=((w@u)*vv-(w@v)*uv)/(uu*vv-uv*uv)
 r=((w@v)*uu-(w@u)*uv)/(uu*vv-uv*uv)
 dist=np.full(len(p),np.inf);inside=(s>=-1e-10)&(r>=-1e-10)&(s+r<=1+1e-10)
 dist[inside]=abs(d[inside])*np.sqrt(nn)
 for x,y in [(a,b),(b,c),(c,a)]:
  z=y-x;l=z@z
  if l<1e-22:continue
  nearest=x+np.clip((p-x)@z/l,0,1)[:,None]*z
  dist=np.minimum(dist,np.linalg.norm(p-nearest,axis=1))
 return dist

def native_convex_error(v):
 error=0.
 for t in v[N.F]:
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length>1e-10:error=max(error,float(((v-t[0])@(n/length)).max()))
 return error

components=[];total_samples=0;maximum_distance=0.;maximum_outside=0.;bad=[];touching117=[]
strict_rejected=set(json.loads((D/'report.json').read_text('utf-8')).get('convex_rejected_ids',[]))
for comp in red['components']:
 i=comp['kept'];ids=comp['original_ids'];v=N.read701(new[i]);h=ConvexHull(v);orig=[N.read701(old[j]) for j in ids];before=np.concatenate(orig)
 origerrors=[native_convex_error(w) for w in orig]
 error=native_convex_error(v);outside=float((before@h.equations[:,:3].T+h.equations[:,3]).max())
 samples=[]
 for t in v[N.F]:
  if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))<1e-11:continue
  samples.extend((t[0]*a+t[1]*b+t[2]*(24-a-b))/24 for a in range(25) for b in range(25-a))
 samples=np.array(samples);ds=np.full(len(samples),np.inf)
 for w in orig:
  for t in w[N.F]:ds=np.minimum(ds,closest(samples,t))
 distance=float(ds.max());maxindex=int(ds.argmax());total_samples+=len(samples)
 native_volume_error=abs(N.volume(v)-h.volume)
 data=dict(kept=i,original_ids=ids,surface_samples=len(samples),maximum_candidate_to_original_actual_triangle_distance_m=distance,maximum_original_vertex_outside_candidate_m=outside,maximum_candidate_actual_F_convex_error_m=error,maximum_source_actual_F_convex_error_m=max(origerrors),native_volume_to_hull_difference_m3=native_volume_error,worst_surface_point=samples[maxindex].tolist())
 data['passed']=bool(distance<5e-5 and outside<3e-5 and error<3e-5)
 components.append(data)
 if not data['passed']:bad.append(data)
 maximum_distance=max(maximum_distance,distance);maximum_outside=max(maximum_outside,outside)
def structure(e):return e.tag,tuple(sorted(e.attrib.items())),(e.text or '').strip(),tuple(structure(c) for c in e)
changed={c['kept'] for c in red['components']};removed={j for c in red['components'] for j in c['original_ids'] if j!=c['kept']}
unchanged=[i for i in new if i not in changed]
assert all(structure(old[i])==structure(new[i]) for i in unchanged)
report=dict(passed=not bad,input_sha256=red['input_sha256'],candidate_sha256=red['sha256'],output_parts=len(new),components=len(components),unchanged_xml_exact=len(unchanged),surface_samples=total_samples,maximum_candidate_to_original_actual_triangle_distance_m=maximum_distance,maximum_original_vertex_outside_candidate_m=maximum_outside,failed_components=bad,component_details=components,game_runtime_test=False)
(D/'independent_validation.json').write_text(json.dumps(report,indent=2),'utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='component_details'},indent=2))
