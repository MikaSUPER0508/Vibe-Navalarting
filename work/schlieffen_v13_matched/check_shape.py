import itertools
from collections import defaultdict
import numpy as np

from base import HULL, V12
from counter import frame
from edit import unit
from loft import perimeter


def faces_at(mesh,ids):
    faces=[]
    for i in ids:
        v,f=mesh[i]
        for tri in v[f]:
            n=unit(np.cross(tri[1]-tri[0],tri[2]-tri[0]))
            if n[2]<-.04:
                faces.append((i,tri,n))
    return faces


def outside_edges(mesh,ids):
    edges=defaultdict(list)
    for i,tri,n in faces_at(mesh,ids):
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            key=tuple(sorted((tuple(a.round(4)),tuple(b.round(4)))))
            edges[key].append((i,n))
    return edges


def grade(mesh,ids):
    angles=[]
    for key,w in outside_edges(mesh,ids).items():
        if len(w)!=2:
            continue
        (i,n),(j,m)=w
        # Only compare visible surface triangles, including each native
        # quad diagonal. The characteristic aft-facing hull normal is -Z.
        cosine=float(np.clip(n@m,-1.,1.))
        value=np.degrees(np.arccos(cosine))
        angles.append((float(value),i,j,np.mean(key,axis=0).tolist()))
    a=np.array([r[0] for r in angles])
    return {"samples":len(a),"median_deg":float(np.median(a)),
            "p90_deg":float(np.quantile(a,.9)),"max_deg":float(a.max()),
            "worst":sorted(angles,reverse=True)[:5]}


def distance_to_vertices(points,vertices):
    return np.linalg.norm(points[:,None,:]-vertices[None,:,:],axis=2).min(1)


def interfaces(plan,g0,m0,g,m):
    former={int(i) for i,(grp,r) in V12["new"].items()
            if r in ("艉柱竖向整板","艉环口齐面整板")}
    new=set(plan["stern"]["ids"])
    hull=set(g[HULL])
    distances={}
    for label,points,old_ids,new_ids in (
        ("艉柱外边界",perimeter(frame()),former,new),
        ("艏部114米接线",np.asarray(plan["bow"]["complete_rings"])[:,0],
         set(g0[HULL])|set(g0["四层水线"]),hull|set(g["四层水线"]))):
        points=np.r_[points,points*[-1.,1.,1.]]
        a=np.concatenate([m0[i][0] for i in old_ids])
        b=np.concatenate([m[i][0] for i in new_ids])
        mm=max(distance_to_vertices(points,a).max(),distance_to_vertices(points,b).max())*1e3
        distances[label]={"points":len(points),"max_vertex_gap_mm":float(mm)}
    return {"junctions":distances,"counter_dihedral_before":grade(m0,former),
            "counter_dihedral_after":grade(m,new)}

