from pathlib import Path
import sys,json,itertools,hashlib,xml.etree.ElementTree as E,numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
D=Path(__file__).parent;NAME='五角星_原生5件';sys.path.insert(0,str(D.parent/'tools'));import native_io as N
path=D/'candidate'/NAME/(NAME+'.napart');root=E.parse(path);cp=root.find('customPart');parts=cp.findall('part');old=E.parse(D/'input'/(NAME+'.napart')).findall('./customPart/part');assert len(parts)==int(cp.get('Parts'))==5 and len({p.get('instanceId') for p in parts})==5
apex=np.array([0.,0.,.12]);front=[];footprints=[];volumes=[];checks=[];vertices=[];corners=np.array(list(itertools.product([0,1],repeat=3)))[:,::-1]
for e in parts:
 assert e.get('id')=='701' and e.find('color').get('hex')=='FF0000';v=N.read701(e);assert np.isfinite(v).all();volume=N.volume(v);assert volume>1e-9;volumes.append(volume);vertices.extend(v);poly=Polygon(v[:,0:2]).convex_hull;footprints.append(poly);top=[];jac=[]
 for point in itertools.product([.05,.5,.95],repeat=3):
  vectors=[]
  for k in range(3):
   w=np.prod([np.where(corners[:,j]==1,point[j],1-point[j]) for j in range(3) if j!=k],axis=0)*np.where(corners[:,k]==1,1,-1);vectors.append(w@v)
  jac.append(float(np.linalg.det(vectors)))
 assert not(min(jac)<-1e-10 and max(jac)>1e-10)
 for fi,t in enumerate(v[N.F]):
  n=np.cross(t[1]-t[0],t[2]-t[0]);length=np.linalg.norm(n)
  if length<1e-12:continue
  n/=length;assert max((v-t[0])@n)<1e-7,('Incorrect native face winding',e.get('instanceId'),fi)
  if n[2]>.00001:top.append((fi,t,n));front.append(t)
 assert len(top)==2 and top[0][0]//2!=top[1][0]//2
 ridge_angle=float(np.degrees(np.arccos(np.clip(top[0][2]@top[1][2],-1,1))));assert ridge_angle>30.
 assert any(np.linalg.norm(p-apex)<1e-8 for p in v)
 checks.append(dict(instanceId=int(e.get('instanceId')),visible_front_triangles=2,ridge_between_separate_native_faces=True,convex_ridge_normal_angle_degrees=ridge_angle,volume=volume))
union=unary_union(footprints);before=unary_union([Polygon(N.read701(e)[:,0:2]).convex_hull for e in old]);assert union.geom_type=='Polygon' and len(union.interiors)==0;assert abs(sum(p.area for p in footprints)-union.area)<1e-9;assert union.symmetric_difference(before).area<1e-9
verts=np.array(vertices);lo,hi=verts.min(0),verts.max(0)
for k,a in enumerate('XYZ'):assert abs(float(cp.get('Size'+a))-(hi[k]-lo[k]))<1e-8 and abs(float(cp.get('Center'+a))-(hi[k]+lo[k])/2)<1e-8
assert abs(sum(volumes)-union.area*.12/3)<1e-8
front=np.array(front)
def surface_z(xy):
 hits=[]
 for t in front:
  a,b,c=t[:,:2];matrix=np.stack((b-a,c-a),axis=1);u,v=np.linalg.solve(matrix,np.array(xy)-a)
  if min(u,v)>=-.000001 and u+v<=1.000001:hits.append(float((1-u-v)*t[0,2]+u*t[1,2]+v*t[2,2]))
 assert hits,('Missing front surface',xy)
 return max(hits)
ridged=[];valleys=[]
mapping=json.loads((D/'build_report.json').read_text('utf8'))['geometry_mapping']
for m in mapping:
 tip=np.array(m['outer_tip'])[:2];inner=np.array(m['inner_after'])[:2];normal=np.array([-tip[1],tip[0]])/np.linalg.norm(tip);q=.5*tip;z=surface_z(q);sides=[surface_z(q+normal*d) for d in [-.005,.005]];assert z>max(sides)+.001;assert abs(z-.06)<1e-7;ridged.append(dict(peak_at_half_radius=z,side_heights=sides))
 normal=np.array([-inner[1],inner[0]])/np.linalg.norm(inner);q=.5*inner;z=surface_z(q);sides=[surface_z(q+normal*d) for d in [-.005,.005]];assert z<min(sides)-.001;valleys.append(dict(valley_height=z,neighbor_heights=sides))
manifest=json.loads((D/'input'/'manifest.json').read_text('utf8'));protected=Path(manifest['protected_ship']['source']);assert hashlib.sha256(protected.read_bytes()).hexdigest()==manifest['protected_ship']['sha256']
out=dict(passed=True,parts=5,native_parts_only=True,front_facets=10,actual_convex_ridges=5,actual_concave_valleys=5,center_relief_m=.12,height_m=float(hi[1]-lo[1]),thickness_range_m=[float(lo[2]),float(hi[2])],flat_back=True,original_outline_preserved=True,no_projection_gaps_or_overlaps=True,positive_volumes=volumes,ridge_checks=checks,actual_surface_ridge_samples=ridged,actual_surface_valley_samples=valleys,protected_V9_unchanged=True,output_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),game_runtime_test=False)
(D/'validation.json').write_text(json.dumps(out,indent=2),'utf8');print(json.dumps({k:v for k,v in out.items() if k not in ['actual_surface_ridge_samples','actual_surface_valley_samples','ridge_checks','positive_volumes']},indent=2))
