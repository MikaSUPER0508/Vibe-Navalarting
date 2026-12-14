from collections import Counter
import json
import xml.etree.ElementTree as ET

import numpy as np

from common import CANDIDATE, HERE, INPUT, LIMIT, RING_GEOMETRY, read_full, sha
from inspect_inputs import HULL
from underwater import CONTACT, Z_RANGE, identify, local_samples, touching
from verify import armor_sections, deck_contacts, middle_rim, open_paths, read_geometry


def partvec(part, tag):
    return np.array([float(part.find(tag).get(k)) for k in "xyz"])


def face_distance(poly, points):
    edge = np.roll(poly, -1, axis=0)-poly
    q = points[:,None,:] - poly[None,:,:]
    area = edge[None,:,0]*q[:,:,1] - edge[None,:,1]*q[:,:,0]
    return (area/np.linalg.norm(edge, axis=1)).min(1)


def ring_joins(parts, openings):
    from common import ng
    stock = np.load(RING_GEOMETRY)["v1148"]
    plane = stock[:, [0, 2]]
    radii = np.linalg.norm(plane, axis=1)

    def polygon(radius):
        q = np.unique(plane[abs(radii-radius)<.000005].round(5), axis=0)
        return q[np.argsort(np.arctan2(q[:,1],q[:,0]))]
    outer, inner = polygon(.5), polygon(.45)
    rows = []
    for opening in openings:
        samples = 0
        minimum = np.inf
        rings = {opening[k] for k in ("exterior", "deck_end", "barrel")}
        assert len(rings) == 3
        for i in rings:
            assert parts[i].get("id") == "1148" and parts[i].get("ignorePhysics") == "true"
        for i, loop in opening["joints"]:
            q = np.array(loop)
            # Sample continuously along each actual projected polygon edge.
            nxt = np.roll(q,-1,axis=0)
            t = np.linspace(0.,1.,9,endpoint=False)
            points = (q[:,None,:]*(1.-t[None,:,None])+nxt[:,None,:]*t[None,:,None]).reshape(-1,3)
            part = parts[i]
            scale = partvec(part,"scale")
            local = (points-partvec(part,"position")) @ ng.rotation(part.find("rotation"))/scale
            axial = (.5-abs(local[:,1]))*scale[1]
            xz = local[:,[0,2]]
            unit_scale = min(scale[0],scale[2])
            radial = np.minimum(face_distance(outer,xz), -face_distance(inner,xz))*unit_scale
            cover = np.minimum(axial,radial)
            minimum = min(minimum, float(cover.min()))
            samples += len(cover)
        rows.append({"name":opening["name"],"surfaces":samples,"minimum_wall_overlap_mm":minimum*1000.})
    return rows


def inspect_underbody(before, after, groups, record):
    zlo, zhi = record["region_z"]
    old, final = [], {}
    for i in groups[HULL]:
        v = after[i][0]
        if v[:,1].max() <= -1.03998:
            q = identify(v)
            if q is not None:
                final[i] = q
    for i, (v, f) in before.items():
        if (v[:,1].max() <= -2.51999 and v[:,2].min() >= zlo-.00008 and v[:,2].max() <= zhi+.00008):
            q = identify(v) if len(v)==8 else None
            if q is not None:
                old.append(q)
    underbody = {i:q for i,q in final.items() if q.corners[0,1]<=-2.52 and
                 q.corners[1,0]>=zlo-.00008 and q.corners[1,1]<=zhi+.00008}
    worst, probes = 0., 0
    for a in old:
        pts = local_samples(a)
        matched = np.zeros(len(pts),dtype=bool)
        for b in underbody.values():
            ok = ((pts>=b.corners[:,0]-.00003)&(pts<=b.corners[:,1]+.00003)).all(1)
            matched |= ok
            if ok.any():
                worst = max(worst, float(max(abs(a.sample(pts[ok])-b.sample(pts[ok])))))
                probes += int(ok.sum())
        assert matched.all()
    contacts, gap = 0, 0.
    for i in record["changed_ids"]:
        a = final[i]
        for j,b in final.items():
            if i==j:
                continue
            for axis in (0,1):
                for side in (0,1):
                    overlap = touching(a,b,axis,side)
                    if overlap:
                        contacts += 1
                        gap = max(gap, float(np.max(np.abs(a.edge(axis,side,overlap)-b.edge(axis,1-side,overlap)))))
    assert gap <= .001 and worst <= .028
    assert len(old)==record["source_parts"] and len(underbody)==record["final_parts"]
    return {"retired":len(old)-len(underbody),"parts_before":len(old),"parts_after":len(underbody),
            "max_m":worst,"probes":probes,"shared_edges":contacts,"edge_error_mm":gap*1000}


def check():
    plan = json.loads((HERE/"build.json").read_bytes())
    assert sha(INPUT)==plan["baseline"] and sha(CANDIDATE)==plan["final"]
    _, p0, g0, m0 = read_full(INPUT)
    _, p, g, m = read_full(CANDIDATE)
    removed = set(map(int,plan["removed"]))
    added = set(map(int,plan["new"]))
    revised = set(plan["modified"])
    assert set(p0)-set(p)==removed and set(p)-set(p0)==added and set(g0)==set(g)
    assert len(p)==plan["parts"]<=LIMIT
    for i in set(p0)-removed-revised:
        assert ET.tostring(p0[i]).strip()==ET.tostring(p[i]).strip()
    assert g0["四层水线"]==g["四层水线"]
    gcheck = read_geometry(p,m,plan)
    assert not gcheck["invalid"] and gcheck["max_snap_mm"]<1.
    water = armor_sections(g,m)
    mk = max(max(row["max_mm"]) for row in water["intervals"])
    assert mk<=1. and all(sum(row["unpaired"])==0 for row in water["intervals"])
    deck = deck_contacts(plan,g,m)
    deck["中段"] = middle_rim(g,m)
    assert all(x["max_gap_mm"]<=1. for x in deck.values())
    rings = ring_joins(p,plan["openings"])
    assert min(x["minimum_wall_overlap_mm"] for x in rings)>1.
    passages = open_paths(m,plan)
    assert all(x["radial_probes"]["0.15"]["blocked"]==0 for x in passages)
    under = inspect_underbody(m0,m,g,plan["underwater"])
    counts = Counter(p[i].get("id") for i in p)
    assert counts["1148"]==9
    report = {"final_sha256":sha(CANDIDATE),"baseline_sha256":sha(INPUT),"pieces":len(p),
              "baseline_pieces":len(p0),"type_counts":dict(counts),"underwater":under,
              "armor_max_mm":mk,"armor_10m":water,"flush_deck_rim":deck,"native_701":gcheck,
              "ring_seats":rings,"passages":passages,"game_runtime_verified":False}
    (HERE/"verification.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"{len(p)}-part readback")
    print("Underbody",under,"10 m armor max mm",round(mk,6))
    print("Ring seats",rings)
    print("Clear parallel rays at 150 mm",[(x["name"],x["radial_probes"]["0.15"]) for x in passages])
    print("701",gcheck)


if __name__=="__main__":
    check()