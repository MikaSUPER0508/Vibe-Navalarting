"""Read-only checks of explicitly selected direct-ship 701 armor meshes."""
import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import LineString
from shapely.ops import polygonize, unary_union
from native_geometry import mesh, ray_hits, volume

EPS = 1e-9

def point(value):
    a = np.asarray(value, dtype=float)
    if a.shape != (3,) or not np.isfinite(a).all():
        raise ValueError("expected finite XYZ")
    return a

def positive(value, zero=False):
    v = float(value)
    if not np.isfinite(v) or v < 0 or (not zero and v == 0):
        raise ValueError("expected positive finite value")
    return v

def distances(p, triangles):
    values = []
    for tri in triangles:
        a, b, c = tri
        n = np.cross(b-a, c-a)
        n2 = np.dot(n, n)
        q = p - n * np.dot(p-a, n) / n2
        u, v, w = b-a, c-a, q-a
        uu, uv, vv = np.dot(u,u), np.dot(u,v), np.dot(v,v)
        s = (np.dot(w,u)*vv-np.dot(w,v)*uv)/(uu*vv-uv*uv)
        t = (np.dot(w,v)*uu-np.dot(w,u)*uv)/(uu*vv-uv*uv)
        if s >= 0 and t >= 0 and s+t <= 1:
            values.append(float(np.linalg.norm(p-q)))
        for x, y in ((a,b),(b,c),(c,a)):
            edge = y-x
            f = np.clip(np.dot(p-x,edge)/np.dot(edge,edge),0,1)
            values.append(float(np.linalg.norm(p-(x+f*edge))))
    return min(values)

def inside(p, triangles):
    a,b,c = np.moveaxis(triangles-p,1,0)
    la,lb,lc = [np.linalg.norm(x,axis=1) for x in (a,b,c)]
    numerator = np.einsum("ij,ij->i",a,np.cross(b,c))
    denominator = la*lb*lc + np.einsum("ij,ij->i",a,b)*lc + np.einsum("ij,ij->i",b,c)*la + np.einsum("ij,ij->i",c,a)*lb
    return abs(float(np.sum(2*np.arctan2(numerator,denominator)))) > 2*np.pi

def section(triangles, z):
    lines = []
    for tri in triangles:
        delta = tri[:,2]-z
        if np.max(np.abs(delta)) <= EPS:
            raise ValueError("section coplanar with face; move station inside interval")
        points = []
        for i,j in ((0,1),(1,2),(2,0)):
            if abs(delta[i]) <= EPS:
                points.append(tri[i,:2])
            if delta[i]*delta[j] < 0:
                points.append((tri[i]+(tri[j]-tri[i])*(-delta[i])/(delta[j]-delta[i]))[:2])
        unique = []
        for p in points:
            if not any(np.linalg.norm(p-q)<=EPS for q in unique):
                unique.append(p)
        if len(unique)==2 and np.linalg.norm(unique[0]-unique[1])>EPS:
            lines.append(LineString(unique))
    if not lines:
        return None
    polygons = list(polygonize(unary_union(lines)))
    if not polygons:
        raise ValueError("unclosed part section")
    return unary_union(polygons)

def check(save, manifest):
    raw = Path(save).read_bytes()
    spec_raw = Path(manifest).read_bytes()
    spec = json.loads(spec_raw.decode("utf-8-sig"))
    nodes = ET.fromstring(raw).findall("ship/part")
    parts = {n.get("instanceId"):n for n in nodes}
    if len(parts)!=len(nodes):
        raise ValueError("duplicate instanceId")
    ids = [str(i) for i in spec["armor_instances"]]
    if not ids or len(ids)!=len(set(ids)):
        raise ValueError("empty or duplicate armor selection")
    meshes = {}
    for i in ids:
        p = parts[i]
        if p.get("id")!="701":
            raise ValueError("only direct-ship 701 supported")
        vertices, faces = mesh(p)
        tri = vertices[faces]
        if not np.isfinite(tri).all() or volume(vertices,faces)<=EPS:
            raise ValueError("invalid mesh")
        if np.any(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)<=EPS):
            raise ValueError("degenerate face")
        meshes[i] = tri
    results = {"sections":[], "thickness":[], "clearance":[]}
    for job in spec.get("sections",[]):
        z = float(job["z"])
        if not np.isfinite(z):
            raise ValueError("invalid station")
        expected = job["expected_cavities"]
        if type(expected) is not int or expected<0:
            raise ValueError("invalid cavity count")
        shapes = [section(t,z) for t in meshes.values()]
        shapes = [s for s in shapes if s is not None]
        shape = unary_union(shapes)
        polys = list(shape.geoms) if shape.geom_type=="MultiPolygon" else [shape] if shape.geom_type=="Polygon" else []
        cavities = sum(len(p.interiors) for p in polys)
        passed = bool(polys) and shape.is_valid and cavities==expected
        for seed in job.get("cavity_seeds",[]):
            from shapely.geometry import Point, Polygon
            xy = np.asarray(seed,dtype=float)
            if xy.shape!=(2,) or not np.isfinite(xy).all():
                raise ValueError("invalid cavity seed")
            passed = passed and any(Polygon(r).contains(Point(xy)) for p in polys for r in p.interiors)
        results["sections"].append(dict(z=z,cavities=cavities,components=len(polys),passed=bool(passed)))
    for job in spec.get("thickness",[]):
        tri = meshes[str(job["instance"])]
        origin, direction = point(job["origin"]),point(job["direction"])
        norm = np.linalg.norm(direction)
        if norm<=EPS:
            raise ValueError("zero direction")
        direction /= norm
        low,high = positive(job["min_m"]),positive(job["max_m"])
        if low>high:
            raise ValueError("reversed bounds")
        if inside(origin,tri) or distances(origin,tri)<=EPS:
            raise ValueError("thickness origin must be outside plate")
        hits = []
        for h in ray_hits(origin,direction,tri):
            if not hits or abs(h-hits[-1])>EPS:
                hits.append(float(h))
        measured = hits[1]-hits[0] if len(hits)==2 else None
        results["thickness"].append(dict(instance=job["instance"],hits=hits,measured_m=measured,
            passed=measured is not None and low<=measured<=high))
    for job in spec.get("clearance",[]):
        center = point(job["center"])
        radius = positive(job["radius_m"],zero=True)
        required = positive(job["min_gap_m"],zero=True)
        nearest = min((distances(center,t),i) for i,t in meshes.items())
        in_solid = any(inside(center,t) for t in meshes.values())
        gap = nearest[0]-radius
        results["clearance"].append(dict(center=center.tolist(),nearest_instance=nearest[1],
            surface_gap_m=gap,center_in_solid=in_solid,passed=not in_solid and gap>=required))
    if any(not results[k] for k in results):
        raise ValueError("all three check lists must be nonempty")
    return dict(passed=all(x["passed"] for rows in results.values() for x in rows),
        sha256=hashlib.sha256(raw).hexdigest(),manifest_sha256=hashlib.sha256(spec_raw).hexdigest(),
        results=results,coverage="selected direct-ship 701; declared stations, ray chords and spherical probes only",
        game_runtime_test=False)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("save",type=Path)
    p.add_argument("manifest",type=Path)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    try:
        report=check(args.save,args.manifest)
    except (ValueError,KeyError,TypeError,OSError,ET.ParseError) as e:
        args.out.write_text(json.dumps(dict(passed=False,input_error=str(e)),ensure_ascii=False,indent=2),encoding="utf8")
        return 2
    args.out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
