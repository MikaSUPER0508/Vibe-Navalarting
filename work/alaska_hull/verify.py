from collections import defaultdict
from hashlib import sha256
from itertools import product
import json
import xml.etree.ElementTree as ET

from build import D, F, MODEL, native, np
from layout import normals
from study import Image, ImageDraw, raster


def game_points(part):
    a = part.find("vertexData")
    v = np.array([[a.get(k+ax) for ax in "xyz"] for k in native.PRE],dtype=np.float32)
    p = np.array([part.find("position").get(ax) for ax in "xyz"],dtype=np.float32)
    assert np.allclose(native.rotation(part.find("rotation")),np.eye(3))
    assert all(float(part.find("scale").get(ax))==1 for ax in "xyz")
    return (v+p).astype(float)


def jacobians(world):
    grid=np.array(list(product([1,0],repeat=3)))[:,[2,1,0]]
    samples=np.array(list(product([.02,.235,.5,.765,.98],repeat=3)))
    terms=np.where(grid[None,:,:],samples[:,None,:],1-samples[:,None,:])
    signs=2*grid-1
    coeffs=np.stack([terms[:,:,[1,2]].prod(2)*signs[:,0],
                     terms[:,:,[0,2]].prod(2)*signs[:,1],
                     terms[:,:,[0,1]].prod(2)*signs[:,2]],axis=1)
    sign=np.sign(np.linalg.det(coeffs[0]@grid))
    return np.linalg.det(coeffs @ world[:,None,:,:])*sign


def verify():
    build=np.load(D/"construction.npz")
    root=ET.parse(MODEL).getroot()
    ps=root.findall("ship/part")
    ids=[int(p.get("instanceId")) for p in ps]
    assert len(ps)<=1500 and len(set(ids))==len(ps)
    assert all(p.get("id")=="701" for p in ps)
    w=np.array([game_points(part) for part in ps])
    v=np.array([native.mesh(part)[0] for part in ps])
    ff=w[:,F]
    abc=ff[:,:2].reshape(-1,3,3)
    z_normal=normals(abc)[:,2].reshape(-1,2)
    direction=w[:,:4,2].mean(1)-w[:,4:,2].mean(1)
    vol=np.array([native.volume(a,F) for a in w])
    jac=jacobians(w)
    area=np.linalg.norm(normals(ff.reshape(-1,3,3)),axis=1).reshape(-1,12)*.5
    ex=build["expected"]
    parts=defaultdict(list)
    for k,p in enumerate(ex):
        for j,xyz in enumerate(p):
            parts[tuple(xyz.round(7))].append((k,j))
    maxgap=0.
    seams=0
    max_key=None
    for key,reps in parts.items():
        if len(reps)<2:
            continue
        ix,iy=np.array(reps).T
        q=w[ix,iy]
        gap=np.linalg.norm(q[:,None]-q[None,:],axis=-1).max()
        if gap>maxgap:
            maxgap=gap
            max_key=key
        seams+=1
    groups=root.findall("ship/partGroups/group")
    group_ids=[int(i) for g in groups for i in g.get("ids").split(",")]
    assert sorted(group_ids)==sorted(ids)
    nsta,nrows,_=build["grid"].shape
    grid_ids=np.arange(int(build["grid_part_count"])).reshape(nsta-1,nrows-1)
    horizontal=list(zip(grid_ids[:,:-1].flatten(),grid_ids[:,1:].flatten()))
    longitudinal=list(zip(grid_ids[:-1].flatten(),grid_ids[1:].flatten()))

    def face_gap(a, b):
        def sorted_vertices(q):
            return sorted(tuple(sorted(tuple(v) for v in t)) for t in q)
        lhs,rhs=map(sorted_vertices,(a,b))
        return np.linalg.norm(np.array(lhs)-rhs,axis=-1).max()

    face_distance=max(
        max(face_gap(ff[a,8:10],ff[b,10:12]) for a,b in horizontal),
        max(face_gap(ff[a,:2],ff[b,2:4]) for a,b in longitudinal),
    )
    assert face_distance<=.001
    assert maxgap<=.001
    assert area.min()>0 and vol.min()>0 and jac.min()>0
    assert np.all(direction>0) and z_normal.min()>0
    expected_error=float(np.linalg.norm(w-ex,axis=-1).max())
    d=dict(
        model_sha256=sha256(MODEL.read_bytes()).hexdigest(), total_parts=len(ps),
        part_counts={g.get("name"):len(g.get("ids").split(",")) for g in groups},
        xyz_min_m=w.min(axis=(0,1)).tolist(),xyz_max_m=w.max(axis=(0,1)).tolist(),
        dimensions_xyz_m=np.ptp(w.reshape(-1,3),axis=0).tolist(),
        all_eight_vertices_distinct=all(len(np.unique(q,axis=0))==8 for q in w),
        minimum_triangle_area_m2=float(area.min()),minimum_volume_m3=float(vol.min()),
        sum_of_part_volumes_m3=float(vol.sum()),
        abc_front_min_mean_z_delta_m=float(direction.min()),
        abc_front_min_triangle_normal_z=float(z_normal.min()),
        forward_failures=np.flatnonzero((direction<=0)|(z_normal.min(1)<=0)).tolist(),
        jacobian_minimum=float(jac.min()),
        jacobian_nonpositive_part_ids=[ids[i] for i in np.where(jac.min(1)<=0)[0]],
        input_to_saved_vertices_max_m=expected_error, shared_vertex_nodes=seams,
        shared_vertex_max_distance_m=float(maxgap),shared_vertex_tolerance_m=.001,
        solid_hull_shared_faces=len(horizontal)+len(longitudinal),
        solid_hull_shared_face_max_distance_m=float(face_distance),
        double_vs_single_precision_max_m=float(np.linalg.norm(v-w,axis=-1).max()),
        shared_vertex_largest_gap_location_m=max_key,
        source_projection_metrics={},
        game_load="Not checked",
    )
    names=build["names"]
    col=np.array([[int(p.find("color").get("hex")[i:i+2],16) for i in (0,2,4)] for p in ps])
    source=build["source"]
    source_colors=np.array([{"Underwater":[140,52,50],"Topsides":[119,124,122],"Decks":[82,87,90]}[x] for x in build["labels"]])
    # These views are rasterized from the game-precision native triangles.
    configs=[
        ("Side profile", [1,0,0],[0,1.5,0],[111,14],6),
        ("Deck plan", [0,1,0],[0,0,0],[111,14],6),
        ("Hull quarter", [1,.43,.38],[0,1.5,0],[110,28],6),
        ("Bow / bulb and bulwark", [1,.40,.69],[0,1.5,80],[33,17],10),
        ("Stern / flight deck and transom", [1,.38,-.66],[0,2,-85],[33,17],10),
    ]
    width=1332
    output=Image.new("RGB",(width,1090),"#18202b")
    draw=ImageDraw.Draw(output)
    y=0
    for i,(name,eye,center,half,px) in enumerate(configs):
        image,depth=raster(ff.reshape(-1,3,3),np.repeat(col,12,axis=0),eye,center,half,px)
        _,obj_depth=raster(source,source_colors,eye,center,half,px)
        valid=np.isfinite(depth)
        base=np.isfinite(obj_depth)
        both=valid&base
        comparison={"silhouette_intersection_over_union":float(both.sum()/(valid|base).sum())}
        if i in (0,3,4):
            diff=abs(depth[both]-obj_depth[both])
            comparison.update(depth_difference_median_m=float(np.median(diff)),
                              depth_difference_p95_m=float(np.quantile(diff,.95)))
        d["source_projection_metrics"][name]=comparison
        x=672 if i==4 else 0
        yy=y-364 if i==4 else y
        draw.text((x+10,yy+5),name,fill=(229,236,246))
        output.paste(image,(x,yy+24))
        if i!=4:y+=image.height+24
    output.crop((0,0,width,y)).save(D/"Preview.png")
    (D/"Verification.json").write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(d,ensure_ascii=False,indent=2))


if __name__=="__main__":
    verify()
