from common import *
from scipy.ndimage import gaussian_filter


def interpolated_hits(points, centers, radii, triangle_plane, triangle_values):
    # Use the projected bounding circles, then barycentric coordinates in
    # the triangle. The result uses the evaluated mesh, not the control cage.
    tree=cKDTree(points)
    candidates=tree.query_ball_point(centers,radii+1e-8)
    for indices, tri, heights in zip(candidates,triangle_plane,triangle_values):
        if not indices:
            continue
        a,b,c=tri;e=b-a;f=c-a
        det=e[0]*f[1]-e[1]*f[0]
        if abs(det)<1e-11:
            continue
        q=points[indices]-a
        u=(q[:,0]*f[1]-q[:,1]*f[0])/det
        v=(e[0]*q[:,1]-e[1]*q[:,0])/det
        inside=(u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7)
        if not np.any(inside):
            continue
        hits=heights[0]+u[inside]*(heights[1]-heights[0])+v[inside]*(heights[2]-heights[0])
        yield np.asarray(indices)[inside],hits


def hits_along(points, triangles, axes, value):
    plane=triangles[:,:,axes]; values=triangles[:,:,value]
    lo=points.min(0);hi=points.max(0)
    valid=np.all((plane.max(1)>=lo-1e-8)&(plane.min(1)<=hi+1e-8),axis=1)
    plane=plane[valid];values=values[valid]
    centers=plane.mean(1)
    radii=np.linalg.norm(plane-centers[:,None,:],axis=2).max(1)
    return interpolated_hits(points,centers,radii,plane,values)


def outside_x(yz,t,side=1):
    far=np.full(len(yz),-np.inf)
    for ids,x in hits_along(yz,t,[1,2],0):
        far[ids]=np.maximum(far[ids],side*x)
    return far


def roughness(field, shape, selected):
    valid=np.isfinite(field).reshape(shape)
    field=np.where(np.isfinite(field),field,0.).reshape(shape)
    norm=gaussian_filter(valid.astype(float),3.4)
    trend=gaussian_filter(field,3.4)/np.maximum(norm,1e-9)
    good=valid & selected & (norm>.999)
    return float(np.sqrt(np.mean((field-trend)[good]**2)))


def check_variant(old, new, by):
    v,f,kind=new
    assert np.isfinite(v).all() and 15<abs(ng.volume(v,f))<43
    xyz=v[f]
    assert np.linalg.norm(np.cross(xyz[:,1]-xyz[:,0],xyz[:,2]-xyz[:,0]),axis=1).min()>1e-11
    edge=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
    assert np.all(np.unique(edge,axis=0,return_counts=True)[1]==2)
    reflection=float(cKDTree(v).query(v*[-1,1,1])[0].max())
    assert reflection < 1.2e-5
    assert np.array_equal(v.min(0)[1:],old[0].min(0)[1:])
    assert np.array_equal(v.max(0)[1:],old[0].max(0)[1:])
    old_t=old[0][old[1]]
    y=np.linspace(5.45,6.844,132)
    z=np.linspace(102.502,106.998,390)
    q=np.stack(np.meshgrid(y,z,indexing='ij'),axis=-1)
    points=q.reshape(-1,2)
    ox=outside_x(points,old_t);nx=outside_x(points,xyz)
    common=np.isfinite(ox)&np.isfinite(nx)
    movement=nx[common]-ox[common]
    study=json.loads((PRIOR/'anchor_study.json').read_text('utf8'))
    skin=[]
    for i in study['surround']:
        if i in by and by[i].find('color').get('hex')!='323232':
            w,h=actual_mesh(by[i]);skin.append(w[h])
    blue=outside_x(points,np.concatenate(skin))
    # Compare the visible shoulder with an equal set of slices of the old
    # shoulder. Ignore the deliberate step at the mastward edge of the mouth.
    validity=(np.isfinite(blue) & np.isfinite(ox))
    gain=int(np.count_nonzero(common & validity & (ox<blue-.0015) & (nx>blue+.0015)))
    patch_ranges=[([5.59,6.235],[106.234,106.938]),([5.56,6.52],[103.435,104.942])]
    patches=[]
    for (ya,yb),(za,zb) in patch_ranges:
        selection=(q[:,:,0]>=ya)&(q[:,:,0]<=yb)&(q[:,:,1]>=za)&(q[:,:,1]<=zb)
        selection &= (~np.isfinite(blue)|(ox>blue+.005)).reshape(q.shape[:2])
        prev=roughness(ox,q.shape[:2],selection); after=roughness(nx,q.shape[:2],selection)
        patches.append(dict(before_mm=prev*1000,after_mm=after*1000,ratio=after/prev))
    hardware=[]
    for i in PRIOR_BUILD['anchor']['position_unchanged_equipment']:
        if by[i].get('id') not in ['894','1194','228']:
            continue
        w,h=actual_mesh(by[i]);s=1 if w[:,0].mean()>0 else -1
        mid=w[h].mean(1)
        fine=np.concatenate([w,mid,(w[h[:,0]]+w[h[:,1]])*.5,(w[h[:,1]]+w[h[:,2]])*.5,(w[h[:,2]]+w[h[:,0]])*.5])
        fine=fine[(fine[:,2]>=102.4999)&(fine[:,2]<=107.0001)]
        if len(fine)==0:
            continue
        ox0=outside_x(fine[:,[1,2]],old_t,s)
        nx0=outside_x(fine[:,[1,2]],xyz,s)
        old_gap=s*fine[:,0]-ox0;new_gap=s*fine[:,0]-nx0
        hardware.append(dict(part=i,samples=len(fine),old_intersections=int((old_gap<-.003).sum()),
                             new_intersections=int((new_gap<-.003).sum()),
                             max_new_depth_m=float(max(0,-new_gap.min()))))
    return dict(vertices=len(v),faces=len(f),volume_m3=float(abs(ng.volume(v,f))),symmetry_m=reflection,
                outward_m=float(movement.max()),inward_m=float(movement.min()),
                new_exposure_points_over_hull=gain,relative_curves=patches,clearance=hardware)


def main():
    _,by=load(SOURCE); ident=PRIOR_BUILD['anchor']['new_1669'];part=by[ident]
    before=read_freeform(PRIOR/'candidate_freeform_mesh.txt',part)
    variants=sys.argv[1:]
    for label in variants:
        m=(D/'candidate_mesh.txt') if label=='final' else (D/f'mesh_{label}.txt')
        res=check_variant(before,read_freeform(m,part),by)
        res['evaluated_mesh_sha256']=sha(m)
        write_json(D/f'curves_{label}.json',res)
        print(label,res)


if __name__=='__main__':
    main()
