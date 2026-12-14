from collections import Counter, defaultdict
import json
import xml.etree.ElementTree as ET

import numpy as np

from edit import CANDIDATE, HERE, INPUT, LIMIT, normals, unit
from inspect_inputs import FLOOR, HULL, RIM, WATER, WOOD, bounds, cut, crossings, load, ng, sha

LAYERS = (-1.04, -.52, 0., .52, 1.04)


def triangles(meshes, ids):
    return np.concatenate([meshes[i][0][meshes[i][1]] for i in ids])


def slice_width(t, y, z, side):
    segment = cut(t, 1, y)
    return np.array([max(side * x, default=np.nan) for x in crossings(segment, 2, z, 0)])


def one_sided_limit(t, y, z, side, direction):
    e = .000002
    a = slice_width(t, y + direction*e, z, side)
    b = slice_width(t, y + direction*e*2., z, side)
    return np.where(np.isfinite(b), 2.*a-b, a)


def armor_sections(groups, meshes):
    hull, water = [triangles(meshes, groups[name]) for name in (HULL, WATER)]
    z_lo, z_hi = hull[:, :, 2].min(), hull[:, :, 2].max()
    levels = np.r_[z_lo, np.arange(-130., 141., 10.), z_hi]
    # Include the standard stations, all sampled belt knots, and points
    # between cuts. Endpoints of a tapered stripe can be single-sided only
    # within the thickness of the two probing planes.
    base = np.unique(np.r_[np.arange(-138.4, 140., .10), levels[1:-1]])
    intervals = [{"from_z_m": float(a), "to_z_m": float(b),
                  "samples": [0, 0], "max_mm": [0., 0.], "unpaired": [0, 0]}
                 for a, b in zip(levels, levels[1:])]
    report = {}
    for y in LAYERS:
        lower = hull if y == -1.04 else water
        upper = hull if y == 1.04 else water
        ends = [v[abs(v[:, :, 1]-y) < .00002, 2] for v in (lower, upper)]
        limit = (max(float(a.min()) for a in ends), min(float(a.max()) for a in ends))
        knots = np.unique(np.r_[ends[0], ends[1]])
        zs = np.unique(np.r_[base, np.round(knots, 6)])
        zs = zs[(zs > limit[0] + .00015) & (zs < limit[1] - .00015)]
        report[str(y)] = {}
        for side in (1, -1):
            a = one_sided_limit(lower, y, zs, side, -1.)
            b = one_sided_limit(upper, y, zs, side, 1.)
            ok = np.isfinite(a) & np.isfinite(b)
            error = np.abs(a-b)*1000.
            k = int(np.nanargmax(error))
            report[str(y)][str(side)] = {
                "samples": int(ok.sum()), "max_mm": float(error[k]), "max_at_z_m": float(zs[k]),
                "one_sided": int((~ok).sum()),
                "over_1_mm": int((error > 1.).sum()), "coverage_z_m": limit,
            }
            col = 0 if side > 0 else 1
            for row in intervals:
                include = (zs >= row["from_z_m"]) & (zs <= row["to_z_m"])
                check = include & ok
                row["unpaired"][col] += int((include & ~ok).sum())
                row["samples"][col] += int(check.sum())
                row["max_mm"][col] = max(row["max_mm"][col], float(error[check].max(initial=0.)))
    return {"layers": report, "intervals": intervals, "limit_mm": 1.}


def deck_contacts(build, groups, meshes):
    rim = triangles(meshes, groups[RIM])
    deck = triangles(meshes, groups[FLOOR] + groups[WOOD])
    outcomes = {}
    for label, profile in build["end_profiles"].items():
        path = np.asarray(profile["deck_interface"])
        path = path[np.argsort(path[:, 2])]
        zs = np.unique(np.r_[np.arange(path[0, 2]+.005, path[-1, 2], .16), path[1:-1, 2]])
        xs = np.interp(zs, path[:, 2], path[:, 0])
        ys = np.interp(zs, path[:, 2], path[:, 1])
        sizes = []
        for z, x, y in zip(zs, xs, ys):
            z += .000002
            r, d = cut(rim, 2, z), cut(deck, 2, z)
            for side in (1., -1.):
                key = np.array([side*x, y, z])
                offsets = []
                for m in (r, d):
                    a = m[:, 0]
                    v = m[:, 1] - a
                    vv = np.einsum("ij,ij->i", v, v)
                    t = np.clip(np.einsum("ij,ij->i", key-a, v)/np.maximum(vv, 1.e-16), 0., 1.)
                    closest = a + t[:, None]*v
                    k = np.argmin(np.linalg.norm(closest-key, axis=1))
                    offsets.append(closest[k])
                gap = np.linalg.norm(offsets[0]-offsets[1])
                height = abs(offsets[0][1]-offsets[1][1])
                sizes.append([gap, height, z, side])
        values = np.asarray(sizes)
        wr = values[np.argmax(values[:, 0])]
        outcomes[label] = {"samples_both_sides": len(values), "max_gap_mm": float(wr[0]*1000),
                           "max_step_mm": float(values[:, 1].max()*1000),
                           "worst_z_m": float(wr[2]), "side": int(wr[3])}
    return outcomes


def closest_on_slice(segments, point):
    a = segments[:, 0]
    b = segments[:, 1] - a
    bb = np.einsum("ij,ij->i", b, b)
    t = np.clip(np.einsum("ij,ij->i", point-a, b)/np.maximum(bb, 1.e-16), 0., 1.)
    nearest = a + t[:, None]*b
    return nearest[np.argmin(np.linalg.norm(nearest-point, axis=1))]


def middle_rim(groups, meshes):
    deck = triangles(meshes, groups[FLOOR] + groups[WOOD])
    result = []
    for i in groups[RIM]:
        v, f = meshes[i]
        lo, hi = v.min(0), v.max(0)
        if lo[2] < -106.001 or hi[2] > 114.001:
            continue
        if lo[0] < 0 < hi[0]:
            # A transverse end strip meets wood across an entire end face.
            # The support underneath it is intentionally one finish layer lower.
            ends = []
            for z, sign in ((lo[2], -1.), (hi[2], 1.)):
                end = v[abs(v[:, 2]-z) <= .00003]
                d = cut(deck, 2, z + sign*.000003)
                if len(end) and len(d):
                    x = max(abs(end[:, 0]))
                    y = max(end[:, 1])
                    samples = [np.array([n*x, y, z]) for n in (-.7, 0., .7)]
                    ends.append([np.linalg.norm(closest_on_slice(d, p)-p) for p in samples])
            if ends:
                result.extend(min(ends, key=max))
            continue
        side = np.sign(v[:, 0].mean())
        for fraction in (.135, .50, .865):
            z = (1.-fraction)*lo[2] + fraction*hi[2]
            r = cut(v[f], 2, z).reshape(-1, 3)
            d = cut(deck, 2, z)
            if len(r) and len(d):
                x = min(side*r[:, 0])
                y = max(r[side*r[:, 0] < x+.002, 1])
                point = np.array([side*x, y, z])
                result.append(np.linalg.norm(closest_on_slice(d, point)-point))
    return {"samples_both_sides": len(result), "max_gap_mm": float(max(result)*1000)}


def splice_checks(build, groups, meshes):
    t = triangles(meshes, groups[HULL] + groups[WATER])
    result = {}
    for name, profile in build["end_profiles"].items():
        z = profile["splice_z_m"]
        left = cut(t, 2, z - .000004)
        right = cut(t, 2, z + .000004)
        ys = np.linspace(-9.51895, min(left[:, :, 1].max(), right[:, :, 1].max())-.00005, 263)
        a, b = crossings(left, 1, ys, 0), crossings(right, 1, ys, 0)
        diffs = [(float(y), float(abs(max(side*p)-max(side*q))*1000.))
                 for y, p, q in zip(ys, a, b) if len(p) and len(q) for side in (1., -1.)]
        result[name] = {"at_z_m": z, "samples": len(diffs),
                        "max_mm": max(d for _, d in diffs), "worst_y_m": max(diffs, key=lambda x: x[1])[0]}
    return result


def read_geometry(parts, meshes, build):
    intended = {int(i): np.array(v) for i, v in build["intended_vertices"].items()}
    contacts = defaultdict(list)
    maximum = 0.
    invalid = []
    for i, p in parts.items():
        if p.get("id") != "701":
            continue
        v, f = meshes[i]
        n = normals(v)
        pair = np.einsum("ij,ij->i", n[::2], n[1::2])
        span = float(v[:4, 2].mean() - v[4:, 2].mean())
        if (span <= 0. or n[:2, 2].sum() <= 0. or ng.volume(v, f) <= 1.e-9 or min(pair) < -1.e-9):
            invalid.append(i)
        if i not in intended:
            continue
        if len(np.unique(intended[i], axis=0)) != 8:
            raise ValueError(("new part must be a closed quad cell", i))
        loc = p.find("vertexData")
        data = np.array([[float(loc.get(k+a)) for a in "xyz"] for k in ng.PRE], dtype=np.float32)
        offset = np.array([float(p.find("position").get(k)) for k in "xyz"], dtype=np.float32)
        actual = (data + offset).astype(float)
        maximum = max(maximum, float(np.linalg.norm(actual-intended[i], axis=1).max()))
        for target, point in zip(intended[i], actual):
            contacts[tuple(target)].append((i, point))
    gap = 0.
    pairs = 0
    for tied in contacts.values():
        for k, (part, a) in enumerate(tied):
            for other, b in tied[k+1:]:
                if other == part:
                    continue
                pairs += 1
                gap = max(gap, float(np.linalg.norm(a-b)))
    return {"701_total": sum(p.get("id") == "701" for p in parts.values()), "invalid": invalid,
            "edited_quad_cells": len(intended), "shared_vertex_pairs": pairs, "max_snap_mm": gap*1000,
            "max_round_trip_mm": maximum*1000}


def open_paths(meshes, build):
    rows = []
    for item in build["openings"]:
        a, b = np.asarray(item["axis"])
        direction = unit(b-a)
        x = unit(np.array([1., 0., 0.]) - direction*direction[0])
        y = np.cross(direction, x)
        lo, hi = np.minimum(a, b)-2., np.maximum(a, b)+2.
        t = np.concatenate([v[f] for v, f in meshes.values()
                            if np.all(v.max(0) >= lo) and np.all(v.min(0) <= hi)])
        length = np.linalg.norm(b-a)
        tests = {}
        for radius in (0., .06, .09, .12, .15, .18):
            angles = np.linspace(0., 2.*np.pi, 32, endpoint=False) if radius else [0.]
            blocked = 0
            for u in angles:
                origin = a-direction*.35+radius*(np.cos(u)*x+np.sin(u)*y)
                hit = ng.ray_hits(origin, direction, t)
                blocked += int((hit < length+.52).any())
            tests[str(radius)] = {"rays": len(angles), "blocked": blocked}
        rows.append({"name": item["name"], "axis_length_m": float(length),
                     "mouth_bounds": bounds(np.asarray(item["mouth"])),
                     "deck_bounds": bounds(np.asarray(item["deck_exit"])), "radial_probes": tests})
    return rows


def counter_faces(meshes, build):
    angles = []
    labels = ("艉竖向外板", "艉锚口上下长板")
    for i, (_, role) in build["new"].items():
        if role not in labels:
            continue
        v, f = meshes[int(i)]
        n = normals(v).reshape(6, 2, 3)
        face = v[f].reshape(6, 6, 3).mean(1)
        area = np.linalg.norm(n, axis=-1).sum(1)
        major = np.flatnonzero(area > .65*area.max())
        j = major[np.argmin(face[major, 2])] if role == labels[1] else major[np.argmax(abs(face[major, 0]))]
        a, b = n[j]
        angles.append(float(np.degrees(np.arccos(np.clip(unit(a) @ unit(b), -1., 1.)))))
    return {"vertical_slabs": len(angles), "median_triangle_angle_deg": float(np.median(angles)),
            "max_triangle_angle_deg": float(np.max(angles))}


def align_blend(build):
    raw = np.load(HERE / "blend_meshes.npz")
    report = {}
    for label, name in (("艏", "gsb038_schlieffen_1944_bow_0"), ("艉", "gsb038_schlieffen_1944_stern_24")):
        coords = raw[name].reshape(-1, 3)[:, [0, 2, 1]].copy()
        coords[:, 2] = 133.31664-coords[:, 2]
        grid = .0005
        cells = defaultdict(list)
        for v in np.unique(coords.round(6), axis=0):
            cells[tuple(np.rint(v/grid).astype(int))].append(v)
        opening = np.unique(np.concatenate([np.asarray(o[key]) for o in build["openings"]
                                            if o["name"].startswith(label)
                                            for key in ("source_mouth", "source_deck_exit")]), axis=0)
        gaps = []
        for v in opening:
            base = np.rint(v/grid).astype(int)
            near = [p for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)
                    for p in cells.get(tuple(base+(dx, dy, dz)), ())]
            gaps.append(min(np.linalg.norm(p-v) for p in near) if near else None)
        report[label] = {"sample_vertices": len(opening), "matched_vertices": sum(d is not None for d in gaps),
                         "max_matched_mm": 1000*max(d for d in gaps if d is not None)}
    return report


def main(path=CANDIDATE):
    build = json.loads((HERE / "build.json").read_bytes())
    if sha(path) != build["final"] or sha(INPUT) != build["baseline"]:
        raise ValueError("build and file hash disagree")
    _, before, base_groups, _ = load(INPUT)
    _, parts, groups, mesh = load(path)
    first = set(map(int, build["removed"]))
    changed = set(build["modified"])
    added = set(map(int, build["new"]))
    assert set(before) - set(parts) == first and set(parts) - set(before) == added
    preserved = set(before) - first - changed
    for i in preserved:
        assert ET.tostring(parts[i]).strip() == ET.tostring(before[i]).strip(), i
    assert set(groups) == set(base_groups)
    for group, ids in groups.items():
        assert ids and len(ids) == len(set(ids)) and set(ids) <= parts.keys()
        assert not (set(base_groups[group]) - first - set(ids))
    assert len(parts) <= LIMIT
    geometry = read_geometry(parts, mesh, build)
    armor = armor_sections(groups, mesh)
    deck = deck_contacts(build, groups, mesh)
    deck["中段"] = middle_rim(groups, mesh)
    seams = splice_checks(build, groups, mesh)
    openings = open_paths(mesh, build)
    counter = counter_faces(mesh, build)
    blend = align_blend(build)
    report = {"ship_sha256": sha(path), "parts": len(parts), "target": LIMIT,
              "base_parts": len(before), "untouched_parts": len(preserved),
              "groups": {name: len(ids) for name, ids in groups.items()},
              "removed_by_region": dict(Counter(build["removed"].values())),
              "added_stern": sum(role.startswith("艉") for _, role in build["new"].values()),
              "midship_merge": dict(Counter(x["groups"][0] for x in build["merges"])),
              "geometry": geometry, "armor_10m": armor, "flush_deck_rim": deck,
              "end_splices": seams, "openings": openings, "counter": counter, "blend_fit": blend,
              "game_runtime_tested": False}
    (HERE / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Geometry", geometry)
    print("Armor", max(max(r["max_mm"]) for r in armor["intervals"]),
          "unpaired", sum(sum(r["unpaired"]) for r in armor["intervals"]))
    print("Deck", deck, "Splices", seams, "Counter", counter)
    print("Openings", [(r["name"], r["radial_probes"]) for r in openings], "BLEND", blend)
    assert not geometry["invalid"] and geometry["max_snap_mm"] <= 1.
    assert all(max(r["max_mm"]) <= 1. and sum(r["unpaired"]) == 0 for r in armor["intervals"])
    assert all(r["max_gap_mm"] <= 1. for r in deck.values())
    assert all(r["max_mm"] <= 1. for r in seams.values())
    assert all(r["radial_probes"]["0.0"]["blocked"] == 0 for r in openings)


if __name__ == "__main__":
    main()
