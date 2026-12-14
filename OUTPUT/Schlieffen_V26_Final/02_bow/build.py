"""Rebuild the V25 bow fitting with paired longitudinal sections."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1] / "Schlieffen_V24_Repairs"
sys.path.insert(0, str(Path.home()/".codex/skills/navalart-native-shipwright/scripts"))
sys.path.insert(0, str(PREVIOUS))
sys.path.insert(0, str(HERE.parents[2]/"work/schlieffen_v4"))
from audit_na import load_model
from native_geometry import F, make_vertex_hull, mesh, ray_hits, volume
from sections import components
from source import load_source

INPUT=HERE.parent/"input.na"
SOURCE=PREVIOUS/"reference.obj"
OUT=HERE/"branch.na"
SOURCE_NAME="gsb038_schlieffen_1944_bow_0"
SOLE=tuple(range(8734,8744))+tuple(range(120001,120017))
BASE=SOLE[:14]
RIM=((6204,6205),(6207,6208),(6210,6211),(6213,6214),
     (6216,6217),(6219,6220),(6222,6223),(6225,6226),
     (6228,6229),(6231,6232),(6234,6235))
WINGS={-1:(12561,12562,12563),1:(12569,12570,12571)}
# Six preserved rim breaks and two diagonal terminations at the body.
# Outer station Z is set from the rim in section construction. The internal Z
# at the last four stations lets the two sole halves embrace the center head
# and run down into the deck without adding short transverse slices.
ROOT_Z=141.544
STATIONS=(
    (141.544,141.544,1.316,9.086,9.061),
    (141.66455,141.66455,1.229,9.181,9.090),
    (142.253845,142.253845,.745,9.363,9.283),
    (142.748940,142.748940,.337,9.395,9.353),
    (143.144086,143.069,0.,9.384,9.375),
    (143.433520,143.433520,0.,9.384,9.362),
    (143.547240,143.567,0.,9.379,9.350),
    (143.611395,143.647,0.,9.369,9.327),
)
# Nominal OBJ wing ridge stations, lofted from the deck heel into the original
# native side head (at X=.850, Z=142.656). Points on the round head's existing
# lower band receive a short physical overlap below its rounded crown.
# Rows are Z, inner X, outer X, inner top Y, outer top Y.
WING_ROWS=(
    (141.66455,1.267,1.615,9.37731,9.19110),
    (142.015,1.068,1.482,9.64175,9.48548),
    (142.300,.879,1.319,9.75875,9.66779),
    (142.653,.747,1.016,9.803,9.803),
)
EDGES=((0,1),(1,3),(3,2),(2,0),(4,5),(5,7),(7,6),(6,4),
       (0,4),(1,5),(2,6),(3,7))


def rim_data(parts,side):
    segments=[]
    for pair in RIM:
        i=pair[0 if side==1 else 1]
        v,_=mesh(parts[i])
        front=v[np.argsort(v[:,2])[-4:]]
        aft=v[np.argsort(v[:,2])[:4]]
        def corner(q):
            return max(q,key=lambda p:(abs(p[0]),p[1]))
        segments.append(np.array([corner(aft),corner(front)]))
    return segments


def rail_at(z,segments):
    all_z=[(row[0,2],row[1,2]) for row in segments]
    index=np.argmin([max(a-z,z-b,0) for a,b in all_z])
    a,b=segments[index]
    return a+(b-a)*((z-a[2])/(b[2]-a[2]))


def write_vertices(part,vertices):
    geometry=make_vertex_hull(part.get("instanceId"),vertices,decimals=8)
    for tag in ("vertexData","position","rotation","scale"):
        part.find(tag).attrib=geometry.find(tag).attrib.copy()


def section(z_out,z_in,x_in,y_in,y_out,side,segments):
    x_out,y_floor,_=rail_at(z_out,segments)
    y_inside=rail_at(z_in,segments)[1]
    q=np.array([[side*x_in,y_inside-.00015,z_in],[x_out,y_floor-.00015,z_out],
                [side*x_in,y_in,z_in],[x_out,y_out,z_out]])
    return q if side==1 else q[[1,0,3,2]]


def polygon_top(parts):
    return np.concatenate([mesh(p)[0][mesh(p)[1]][10:12] for p in parts])


def highest(tris,x,z,y0=9.93):
    hits=ray_hits([x,y0,z],[0,-1,0],tris)
    return float(y0-hits[0]) if len(hits) else None


def wing_sections(sole_triangles,side):
    for z,inner,outer,yi,yo in WING_ROWS:
        lo=[]
        for x in [side*inner,side*outer]:
            y=highest(sole_triangles,x,z)
            if y is None:
                raise ValueError(("wing heel outside sole",side,x,z))
            lo.append(y-.014)
        q=np.array([[side*inner,lo[0],z],[side*outer,lo[1],z],
                    [side*inner,yi,z],[side*outer,yo,z]])
        yield q if side==1 else q[[1,0,3,2]]


def reconstruct():
    m=load_model(INPUT)
    shape={}
    for side in [-1,1]:
        segments=rim_data(m.parts,side)
        stations=[section(*s,side,segments) for s in STATIONS]
        ids=BASE[int(side==1)::2]
        for i,a,b in zip(ids,stations,stations[1:]):
            write_vertices(m.parts[i],np.r_[b,a])
            shape[i]=mesh(m.parts[i])[0]
        heights=polygon_top([m.parts[i] for i in ids])
        wing=list(wing_sections(heights,side))
        for i,a,b in zip(WINGS[side],wing,wing[1:]):
            write_vertices(m.parts[i],np.r_[b,a])
            shape[i]=mesh(m.parts[i])[0]
    removed=set(SOLE)-set(BASE)
    for i in sorted(removed):
        m.ship.remove(m.parts[i])
    for g in m.groups:
        ids=g.get("ids").split(",")
        g.set("ids",",".join(i for i in ids if int(i) not in removed))
    ET.indent(m.tree,space="  ")
    ET.ElementTree(m.tree).write(OUT,encoding="utf-8",xml_declaration=True)
    verify(shape.keys(),removed)


def angle(u,v):
    return float(np.degrees(np.arccos(np.clip(u@v/(np.linalg.norm(u)*np.linalg.norm(v)),-1,1))))


def dist_segment(p,a,b):
    q=b-a
    return float(np.linalg.norm(p-(a+np.clip((p-a)@q/(q@q),0,1)*q)))


def verify(changed,removed):
    m=load_model(OUT)
    v={i:mesh(m.parts[i])[0] for i in changed}
    interfaces=[]
    tangent={"before":{}, "after":{}}

    def interface(label,ia,ib,sa,sb):
        p,q=v[ia][sa],v[ib][sb]
        ds=np.linalg.norm(p[:,None]-q[None,:],axis=2)
        fw,bw=ds.min(axis=1),ds.min(axis=0)
        forward=np.argmin(ds,axis=1)
        backward=np.argmin(ds,axis=0)
        bijective=len(set(forward))==len(p)==len(q)==len(set(backward))
        if not bijective or max(fw.max(),bw.max())>.001:
            raise ValueError((label,ia,ib,ds))
        # Equality of the complete four-point section plus identical section
        # edge incidence proves no hanging endpoint and no polygon T contact.
        edges={(0,1),(1,3),(2,3),(0,2)}
        assert {tuple(sorted((forward[a],forward[b]))) for a,b in edges}==edges
        interfaces.append(dict(interface=label,ids=[ia,ib],points_each=len(p),unmatched=0,
                               max_gap_m=float(max(fw.max(),bw.max()))))

    def top_turn(ids,model):
        ns=[]
        for i in ids:
            q,f=mesh(model.parts[i])
            t=q[f[10:12]]
            a=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
            ns.append(a.sum(0))
        return [angle(a,b) for a,b in zip(ns,ns[1:])]

    before=load_model(INPUT)
    rim_max={}
    wing_contact={}
    for side in [-1,1]:
        ids=BASE[int(side==1)::2]
        for ia,ib in zip(ids,ids[1:]):
            interface("sole station",ia,ib,[0,1,2,3],[4,5,6,7])
        wings=WINGS[side]
        for ia,ib in zip(wings,wings[1:]):
            interface("wing station",ia,ib,[0,1,2,3],[4,5,6,7])
        tangent["before"][str(side)]=top_turn(wings,before)
        tangent["after"][str(side)]=top_turn(wings,m)
        segments=rim_data(m.parts,side)
        gaps=[]
        for i in ids:
            a,b=v[i][[0,4] if side==-1 else [1,5]]
            for t in np.linspace(0,1,11):
                q=(1-t)*a+t*b
                d=min(dist_segment(q,*s) for s in segments)
                gaps.append(d)
        rim_max[str(side)]=max(gaps)
        assert max(gaps)<.001,(side,max(gaps))
        # Check lower wing under its whole footprint, away from exposed seam edges.
        wing_gaps=[]
        s_top=polygon_top([m.parts[i] for i in ids])
        for i in wings:
            points=v[i][[0,1,4,5]]
            for a,b,c in points[[[0,1,2],[1,2,3]]]:
                for o,t in [(.1,.1),(.1,.7),(.7,.1),(.25,.25)]:
                    q=a+(b-a)*o+(c-a)*t
                    h=highest(s_top,q[0],q[2])
                    if h is None:
                        raise ValueError(("wing unseated",i,q))
                    wing_gaps.append(float(h-q[1]))
        assert min(wing_gaps)>=-0.001,(side,min(wing_gaps),max(wing_gaps))
        wing_contact[str(side)]=[min(wing_gaps),max(wing_gaps)]

    # Four center vertices on both same-sized panels starting at the slanted
    # first contact (old transverse seam at 143.100 is inside the same parts).
    center_rows=[]
    for row in range(3,7):
        left,right=BASE[2*row:2*row+2]
        if row==3:
            left_points,right_points=v[left][[1,3]],v[right][[0,2]]
            delta=np.linalg.norm(left_points-right_points,axis=1)
            assert max(delta)<1e-7
            center_rows.append({"ids":[left,right],"first_center_edge_ends_m":left_points.tolist(),
                                "point_pairs":2,"max_gap_m":float(max(delta)),"unmatched":0})
        else:
            interface("sole mirrored center",left,right,[1,3,5,7],[0,2,4,6])

    vols=[]
    edge_min=float("inf")
    face_min=float("inf")
    for i,pts in v.items():
        delta=np.linalg.norm(pts[np.array(EDGES)[:,0]]-pts[np.array(EDGES)[:,1]],axis=1)
        edge_min=min(edge_min,float(delta.min()))
        t=pts[F]
        q=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        face_min=min(face_min,float(np.linalg.norm(q,axis=1).min()*.5))
        vol=volume(pts,F)
        assert vol>0 and pts[:4,2].mean()>pts[4:,2].mean() and all(q[:2,2]>0),i
        vols.append(vol)
    assert edge_min>.001 and face_min>0

    heights={}
    heads=(8744,12565,12573)
    s_top=polygon_top([m.parts[i] for i in BASE])
    for i in heads:
        q,_=mesh(m.parts[i])
        face=q[np.isclose(q[:,1],q[:,1].min(),atol=1e-7)]
        hits=[]
        for x,y,z in np.r_[face.mean(0)[None,:], .92*face+.08*face.mean(0)]:
            h=highest(s_top,x,z)
            if h is None:
                raise ValueError(("unsupported head",i,x,z))
            hits.append(float(h-y))
        assert min(hits)>-.001,(i,min(hits),max(hits))
        heights[str(i)]=dict(probes=len(hits),min_signed_overlap_m=min(hits),
                             max_hidden_overlap_m=max(hits),max_open_distance_m=max(0.,-min(hits)))

    # A transverse ray in the actual last raised wing joint meets the 0 head.
    head_inside={}
    for j,(side,head) in enumerate([(-1,12567),(1,12575)]):
        q,f=mesh(m.parts[head])
        cap=ray_hits([0,9.794,142.653],[side,0,0],q[f])
        x_end=abs(v[WINGS[side][-1]][:4,0])
        assert len(cap)>=2 and cap[0]<min(x_end)<max(x_end)<cap[-1],(side,cap,x_end)
        head_inside[str(side)]={"wing_root_x_span_m":[float(min(x_end)),float(max(x_end))],
                                "round_head_x_span_m":[float(cap[0]),float(cap[-1])],
                                "overshoot_m":0.}
    # Preserve the high portion of both existing cable leads at each station.
    possible=set(changed)|set(range(8744,8748))|set(range(12561,12577))
    fittings=np.concatenate([mesh(m.parts[i])[0][mesh(m.parts[i])[1]] for i in sorted(possible&m.parts.keys())])
    probes=0
    for side in (-1,1):
        for y in np.linspace(9.42,9.73,5):
            for x in np.linspace(.402,.542,5):
                for z in np.linspace(142.76,143.11,9):
                    rays=ray_hits([side*x,y,z],[0,0,1],fittings)
                    assert not len(rays[rays<.15]),(side,x,y,z,rays)
                    probes+=1

    d=load_source(SOURCE,{SOURCE_NAME})
    source_skin=components(next(t for key,t in d.items() if key[1].startswith("bc55d399")))[0]
    source_skin=source_skin[(source_skin[:,:,2].max(1)>141.6)&(source_skin[:,:,2].min(1)<142.72)]
    source_read=[]
    for side in [-1,1]:
        for i in WINGS[side]:
            q=v[i][[2,3,6,7]]
            for a,b,c in q[[[0,1,2],[1,2,3]]]:
                x,y,z=(a+b+c)/3
                actual=highest(source_skin,x,z,9.98)
                if actual is not None and actual>9.1:
                    source_read.append(abs(y-actual))
    world_roof=np.array([[[x,highest(source_skin,x,z,9.98),z] for x in (xi,xo)]
                         for z,xi,xo,_,_ in WING_ROWS])
    source_normals=[]
    for a,b in zip(world_roof,world_roof[1:]):
        t=np.array([*b,*a])[[[3,0,1],[3,2,0]]]
        source_normals.append(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]).sum(0))
    tangent["source_same_stations"]=[angle(a,b) for a,b in zip(source_normals,source_normals[1:])]
    tangent["stations_m"]=[row[0] for row in WING_ROWS[1:-1]]
    report={
      "input_sha256":hashlib.sha256(INPUT.read_bytes()).hexdigest(),
      "source_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
      "branch_sha256":m.report["sha256"],"output_parts":len(m.parts),"parts_changed":sorted(changed),
      "sole_count_before":len(SOLE),"sole_count_after":len(BASE),"wing_count":6,
      "removed":sorted(removed), "forward_701_pass":len(v),"min_positive_volume_m3":min(vols),
      "min_real_701_edge_m":edge_min,"min_actual_triangle_area_m2":face_min,
      "short_edges_below_1mm":0,"degenerate_triangles":0,
      "old_t_junction_z_m":143.100,"new_interface_at_old_location":False,
      "first_midline_edge":center_rows,"zero_t_junction":True,"two_way_interfaces":interfaces,
      "all_unmatched_vertices":0,"max_shared_vertex_gap_m":max(i["max_gap_m"] for i in interfaces),
      "rim_contour_samples_per_side":77,"max_outboard_lower_edge_rim_distance_m":rim_max,
      "wing_bottom_hidden_overlap_m":wing_contact,"wing_roof_normal_turn_degrees":tangent,
      "head_base_vertical_overlap_m":heights,"wing_end_inside_round_head":head_inside,
      "unchanged_open_slot_samples":probes,
      "obj_wing_roof_vertical_samples_m":{"count":len(source_read),"max":max(source_read),
                                         "rms":float(np.sqrt(np.mean(np.square(source_read))))},
      "source_to_world":"OBJ XYZ * 15"
    }
    (HERE/"report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print({k:v for k,v in report.items() if k!="two_way_interfaces"})


if __name__=="__main__":
    reconstruct()

