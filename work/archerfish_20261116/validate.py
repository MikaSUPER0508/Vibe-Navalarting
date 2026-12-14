from pathlib import Path
import sys,json,hashlib,collections,itertools
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'));sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np,trimesh
from scipy.spatial import cKDTree
from shapely.geometry import Polygon,LineString
from shapely.ops import unary_union
import native_geometry as N

raw=(D/'candidate.na').read_bytes();root=E.fromstring(raw);parts=root.findall('./ship/part');meta=json.loads((D/'parts.json').read_text('utf-8'));md={r['instanceId']:r for r in meta};vs={};fs={};vols=[];jacbad=[];allv=[];types=collections.Counter()
coords=np.array([[1,1,1],[0,1,1],[1,0,1],[0,0,1],[1,1,0],[0,1,0],[1,0,0],[0,0,0]])
for p in parts:
    k=int(p.get('instanceId'));v,f=N.mesh(p);vs[k]=v;fs[k]=f;allv.append(v);types[p.get('id')]+=1;vol=N.volume(v,f);vols.append(vol)
    assert vol>0 and np.isfinite(v).all(),(k,vol)
    if p.get('id')=='701':
        for u in itertools.product([.07,.5,.93],repeat=3):
            factors=np.where(coords,np.array(u),1-np.array(u));grad=[]
            for a in range(3):
                other=[i for i in range(3) if i!=a];w=(coords[:,a]*2-1)*factors[:,other].prod(1);grad.append(w@v)
            determinant=np.linalg.det(np.array(grad).T)
            if determinant<-1e-10:jacbad.append([k,float(determinant)]);break
assert not jacbad,jacbad[:10]
ids=list(vs);assert len(ids)==len(set(ids))==len(parts)
refs=[]
for g in root.findall('./ship/partGroups/group'):
    members=[int(x) for x in g.get('ids').split(',')];assert set(members)<=set(ids);assert int(g.get('primary')) in members;refs.extend(members)
assert set(refs)==set(ids)
body=[r for r in meta if r['geometry']=='full_width_shared_section'];stationmap=collections.defaultdict(list)
for r in body:stationmap[r['station']].append(r)
tri=[]
for st,rr in stationmap.items():
    low=min(r['band'] for r in rr);high=max(r['band_end'] for r in rr)
    for r in rr:
        v=vs[r['instanceId']];faces=list(range(4,8))
        if r['band']==low:faces.extend([10,11])
        if r['band_end']==high:faces.extend([8,9])
        if st==min(stationmap):faces.extend([2,3])
        if st==max(stationmap):faces.extend([0,1])
        tri.extend(v[N.F[faces]])
tri=np.array(tri);area=np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1);tri=tri[area>1e-10]
v,f=np.unique(np.round(tri.reshape(-1,3),8),axis=0,return_inverse=True);model=trimesh.Trimesh(v,f.reshape(-1,3),process=False)
np.savez_compressed(D/'actual_exterior.npz',v=v,f=f.reshape(-1,3))
seam=0.
def profile(rr,front):
    lines=[]
    for r in rr:
        q=vs[r['instanceId']][[0,2] if front else [4,6]]
        if abs(q[0,1]-q[1,1])>1e-10:lines.append(q)
    return np.array(lines)
for st in sorted(stationmap):
    if st+1 not in stationmap:continue
    a,b=profile(stationmap[st],True),profile(stationmap[st+1],False)
    y=np.unique(np.r_[a[:,:,1].ravel(),b[:,:,1].ravel()]);a0,a1=a[:,0],a[:,1];b0,b1=b[:,0],b[:,1]
    def widths(lo,hi):
        t=(y[:,None]-lo[None,:,1])/(hi[None,:,1]-lo[None,:,1]);x=lo[None,:,0]+t*(hi[None,:,0]-lo[None,:,0]);return np.max(np.where((t>=-1e-7)&(t<=1+1e-7),x,-np.inf),axis=1)
    wa,wb=widths(a0,a1),widths(b0,b1);valid=np.isfinite(wa)&np.isfinite(wb);seam=max(seam,float(max(abs(wa[valid]-wb[valid]))))
assert seam<.0001,seam
vv=np.concatenate(allv);sym=cKDTree(vv).query(vv*[-1,1,1])[0].max();assert sym<.0001,sym
src=np.load(D/'hull_source.npz');source=trimesh.Trimesh(src['v'],src['f'],process=False)
np.random.seed(11596)
p,_=trimesh.sample.sample_surface(model,12000);q,_=trimesh.sample.sample_surface(source,12000)
def distances(a,m):
    return np.concatenate([trimesh.proximity.closest_point(m,b)[1] for b in np.array_split(a,12)])
pd=distances(p,source);qd=distances(q,model)
def stats(a,dist):
    k=int(np.argmax(dist));return dict(samples=len(a),median=float(np.median(dist)),p95=float(np.percentile(dist,95)),p99=float(np.percentile(dist,99)),sampled_max=float(max(dist)),maximum_location=a[k].tolist())
errors=dict(model_to_source_m=stats(p,pd),source_to_model_m=stats(q,qd))
# Projections use actual triangles. Only outer boundaries contribute to contour
# measurements; deliberately closed source apertures are reported above in 3D.
projections={}
for name,axes in [('side',[2,1]),('top',[2,0])]:
    shapes=[]
    for mesh in (source,model):
        polys=[Polygon(t[:,axes]) for t in mesh.triangles]
        poly=unary_union([x for x in polys if x.area>1e-9]);poly=poly.buffer(.00004).buffer(-.00004)
        if poly.geom_type=='MultiPolygon':poly=max(poly.geoms,key=lambda x:x.area)
        shapes.append(Polygon(poly.exterior))
    a,b=shapes;hd=a.boundary.hausdorff_distance(b.boundary)
    projections[name]=dict(boundary_hausdorff_m=float(hd),symmetric_difference_area_m2=float(a.symmetric_difference(b).area),reference_area_m2=float(a.area))
    (D/f'outline_{name}.json').write_text(json.dumps(dict(source=list(a.exterior.coords),model=list(b.exterior.coords))),encoding='utf-8')
report=dict(sha256=hashlib.sha256(raw).hexdigest(),parts=len(parts),types=dict(types),groups={g.get('name'):len(g.get('ids').split(',')) for g in root.findall('./ship/partGroups/group')},bounds=[vv.min(0).tolist(),vv.max(0).tolist()],positive_volumes=True,minimum_part_volume_m3=min(vols),sampled_jacobian_negative_parts=jacbad,maximum_hull_station_seam_m=seam,maximum_mirrored_vertex_distance_m=float(sym),source_geometry_errors=errors,body_projected_outer_contours=projections,source_scale=15,game_runtime_test=False,limitations='Source flood holes, torpedo-door recesses, anchor pocket and bow-plane root recesses closed/smoothed. Base camouflage colors only. Appended planes, shafts and rudder are geometry, not control/propulsion equipment.')
(D/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(report,ensure_ascii=False,indent=2))
