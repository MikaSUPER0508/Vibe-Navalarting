from pathlib import Path
import sys,json,hashlib,collections
import xml.etree.ElementTree as ET
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'));sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
import trimesh
from scipy.spatial import ConvexHull
from shapely.geometry import Polygon
from shapely.ops import unary_union
import native_geometry as ng
from inspect_custom_part import inspect_custom

def samples(T,n=7000):
    rng=np.random.default_rng(316);area=np.linalg.norm(np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]),axis=1)/2
    idx=rng.choice(len(T),n,p=area/area.sum());a=rng.random((n,2));a[a.sum(1)>1]=1-a[a.sum(1)>1]
    p=T[idx,0]+a[:,0,None]*(T[idx,1]-T[idx,0])+a[:,1,None]*(T[idx,2]-T[idx,0]);return np.vstack([p,T.reshape(-1,3)])
def distances(p,T):
    mesh=trimesh.Trimesh(vertices=T.reshape(-1,3),faces=np.arange(len(T)*3).reshape(-1,3),process=False)
    out=[]
    for i in range(0,len(p),80):out.extend(trimesh.proximity.closest_point_naive(mesh,p[i:i+80])[1].tolist())
    out=np.array(out);return dict(max_sampled=float(out.max()),p99=float(np.percentile(out,99)),mean=float(out.mean()),samples=len(out))
s=np.load(D/'main_mesh.npz');source=s['v'][s['f']];paths=np.array(json.loads((D/'cowl_paths.json').read_text(encoding='utf-8')))
reports={}
for mode in ['front','rear']:
    build=json.loads((D/(mode+'_build.json')).read_text(encoding='utf-8'));path=Path(build['path']);cp=ET.parse(path).find('customPart');origin=np.array(build['local_to_source_translation']);tags=build['tag_by_instance'];parts=cp.findall('part')
    structure=inspect_custom(path,max_parts=160)
    errors=list(structure['errors']);vols=[];convex=[];target=[];body=[];jacobians=[];top_normals=[]
    for p in parts:
        v,f=ng.mesh(p);v+=origin;tag=tags[p.get('instanceId')];volume=ng.volume(v,f);vols.append(volume)
        if volume<=1e-10:errors.append('nonpositive '+p.get('instanceId'))
        if p.get('id')=='701':
            ce=ng.convex_error(v,f);convex.append(ce)
            # Trilinear hexahedron Jacobian signs (collapsed triangular cells have zero at their collapsed edge).
            # F-order maps conventional x/y/z corners to [0,1,2,3,4,5,6,7] below.
            local=v[[0,1,3,2,4,5,7,6]]
            for a,b,c in [(x,y,z) for x in [.1,.5,.9] for y in [.1,.5,.9] for z in [.1,.5,.9]]:
                du=(1-c)*((1-b)*(local[1]-local[0])+b*(local[2]-local[3]))+c*((1-b)*(local[5]-local[4])+b*(local[6]-local[7]))
                dv=(1-c)*((1-a)*(local[3]-local[0])+a*(local[2]-local[1]))+c*((1-a)*(local[7]-local[4])+a*(local[6]-local[5]))
                dw=(1-a)*(1-b)*(local[4]-local[0])+a*(1-b)*(local[5]-local[1])+a*b*(local[6]-local[2])+(1-a)*b*(local[7]-local[3])
                jacobians.append(-np.linalg.det(np.array([du,dv,dw])))
        if tag=='hood':target.extend(v[f[8:10]])
        if tag=='barrel':body.append(Polygon(v[ConvexHull(v[:,[0,2]]).vertices][:,[0,2]]))
        if tag=='lower_deck':
            t=v[f[2:4]];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]);n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],1e-20);top_normals.extend(n.tolist())
    if mode=='front':refpaths=paths
    else:
        refpaths=paths[:,:4].copy();refpaths[:,:,2]-=22.5
    refpoints=refpaths.reshape(-1,3)
    keep=np.min(np.linalg.norm(source[:,:,:,None]-refpoints.T[None,None,:,:],axis=2),axis=2) if False else None
    from scipy.spatial import cKDTree
    dd,_=cKDTree(refpoints).query(source.reshape(-1,3));mask=dd.reshape(-1,3).max(1)<.003;ref=source[mask]
    # Avoid the source's horizontal annulus; retain only its outer loft sides.
    ref=ref[np.ptp(ref[:,:,1],axis=1)>.01]
    target=np.array(target)
    hood=dict(model_to_OBJ=distances(samples(target),ref),OBJ_to_model=distances(samples(ref),target))
    if max(hood['model_to_OBJ']['max_sampled'],hood['OBJ_to_model']['max_sampled'])>.18:errors.append('hood deviation > 0.18m')
    ringdata=json.loads((D/'sections.json').read_text(encoding='utf-8'))['front'];q=np.array(next(r['points'] for r in ringdata if r['y']==18.4125))[:,[0,2]]
    if mode=='rear':q[:,1]-=22.5
    refp=Polygon(q[ConvexHull(q).vertices]);modp=unary_union(body)
    shape=dict(hausdorff_m=float(refp.boundary.hausdorff_distance(modp.boundary)),symmetric_difference_area_m2=float(refp.symmetric_difference(modp).area),source_area_m2=refp.area)
    if shape['hausdorff_m']>.12:errors.append('barrel deviation > 0.12m')
    if min(jacobians)<-1e-7:errors.append('negative sampled Jacobian')
    reports[mode]=dict(passed=not errors,sha256=structure['sha256'],structure=structure,parts=len(parts),minimum_volume=min(vols),maximum_701_convexity_plane_error=max(convex),minimum_sampled_Jacobian=min(jacobians),barrel_cross_section=shape,hood_surface=hood,lower_deck_top_normals=top_normals,errors=errors,game_runtime_test=False)
    print(mode,json.dumps({k:v for k,v in reports[mode].items() if k not in ['structure','lower_deck_top_normals']},ensure_ascii=False))
(D/'validation.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
if not all(r['passed'] for r in reports.values()):raise SystemExit(1)
