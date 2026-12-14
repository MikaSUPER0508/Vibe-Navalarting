import json
import xml.etree.ElementTree as ET

import numpy as np

from barbettes import FINAL
from check_inputs import distance_to_mesh
from fit_sections import ray_x_batch
from repair import BLOCK, GROUP, HERE, ID, check_forward, color, hash_bytes, make_child, ng, read, verts

OUT = HERE / "Schlieffen_V33_Red_Seams_Barbettes_Aft10.na"
ZONE = set(range(66000, 66034))
KEEP = {66010, 66014}


def prism(points):
    yz = np.asarray(points)[:, 1:]
    # Walk from the rear lower edge to the forward lower edge, viewed
    # from starboard in Z/Y. The same ring maps to both sides of the 701.
    area = np.sum(yz[:, 1] * np.roll(yz[:, 0], -1) - yz[:, 0] * np.roll(yz[:, 1], -1))
    ring = np.asarray(points)[::1 if area > 0 else -1]
    choices = [np.roll(ring, -i, axis=0) for i in range(len(ring))]
    if len(ring) == 3:
        choices = [np.vstack((v, v[0])) for v in choices]
    best = None
    for a, b, c, d in choices:
        v = np.vstack([point * [sign, 1, 1] for point in (b, c, a, d) for sign in (-1, 1)])
        if ng.volume(v, ng.F) <= 0:
            continue
        faces = v[ng.F[:2]]
        forward = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])[:, 2]
        separation = v[:4, 2].mean() - v[4:, 2].mean()
        if min(forward) > 0 and separation > 0 and (best is None or separation > best[0]):
            best = separation, v
    assert best is not None, points
    return best[1]


def panels(parts):
    def q(iid, i):
        return verts(parts[iid])[i]

    # Junctions on the side, as measured from the original parts.
    f0, f1 = q(66003, 1), q(66009, 3)
    g0, g1 = q(66001, 1), q(66009, 7)
    m0 = np.array([7.011, 3.0795, -112.])
    m1 = q(66007, 3)
    l, h = q(66007, 5), q(66005, 7)
    k, u = q(66024, 5), q(66024, 7)
    t, r = q(66024, 3), q(66027, 3)
    p, e = q(66015, 5), q(66015, 7)
    s, j = q(66011, 5), q(66015, 1)
    return {
        66003: prism([g0, f0, f1, g1]),
        66008: prism([m0, g0, g1, m1]),
        66007: prism([l, m0, m1, h]),
        66024: prism([k, r, t, u]),
        66030: prism([k, l, h, r]),
        66022: prism([k, u, e]),
        66015: prism([p, k, e]),
        66012: prism([s, k, j]),
    }


def geometry(parts, ids, side):
    use = ng.F[[4, 5] if side == 1 else [6, 7]]
    return np.concatenate([verts(parts[i])[use] for i in ids]) * [side, 1, 1]


def compare_surface(before, after, kept):
    gaps, distances, vertex_distances = [], [], []
    for sign in (1, -1):
        old = geometry(before, ZONE, sign)
        new = geometry(after, kept, sign)
        grid = np.array(np.meshgrid(np.arange(3.081, 5.37, .013),
                                    np.arange(-125.495, -106, .04))).reshape(2, -1).T
        x, y = ray_x_batch(old, grid), ray_x_batch(new, grid)
        mask = np.isfinite(x) & np.isfinite(y)
        distances.extend(abs(x[mask] - y[mask]))
        gaps.append(int((np.isfinite(x) & ~np.isfinite(y)).sum()))
        for original, replacement in ((old, new), (new, old)):
            for point in np.unique(original.reshape(-1, 3), axis=0):
                vertex_distances.append(distance_to_mesh(replacement, point))
    return max(distances), sum(gaps), max(vertex_distances)


def main():
    raw = FINAL.read_bytes()
    report = json.loads((HERE / "barbettes.json").read_text("utf-8"))
    assert hash_bytes(raw) == report["final_sha256"]
    root, parts = read(raw)
    replacement = panels(parts)
    kept = KEEP | replacement.keys()
    removed = ZONE - kept
    assert len(kept) == 10
    shape = {(color(parts[i]), parts[i].find("armor").get("value"), parts[i].get("ignorePhysics"))
             for i in ZONE}
    assert shape == {("6B777B", "0", None)}
    before_groups = root.findall(".//partGroups/group")
    locations = [tuple(g.get("hotkey") for g in before_groups if str(i) in g.get("ids").split(","))
                 for i in ZONE]
    assert len(set(locations)) == 1 and all(g.get("primary") not in set(map(str, removed)) for g in before_groups)
    eol = b"\r\n" if b"\r\n" in raw else b"\n"

    def patch(match):
        iid = int(ID.search(match[0])[1])
        if iid in removed:
            return b""
        if iid not in replacement:
            return match[0]
        q = make_child(parts[iid], iid, replacement[iid], color(parts[iid]))
        q.tail = None
        for child in q:
            child.tail = "\n    " if child is q[-1] else "\n      "
        return b"    " + ET.tostring(q).replace(b"\n", eol)

    def membership(match):
        return match[1] + b",".join(i for i in match[2].split(b",") if not i.isdigit() or int(i) not in removed) + match[3]

    candidate = GROUP.sub(membership, BLOCK.sub(patch, raw))
    OUT.write_bytes(candidate)
    saved = OUT.read_bytes()
    _, after = read(saved)
    def raw_blocks(data):
        return {int(ID.search(m[0])[1]): m[0] for m in BLOCK.finditer(data)}
    before_blocks = raw_blocks(raw)
    after_blocks = raw_blocks(saved)
    assert set(after) == set(parts) - removed
    assert all(after_blocks[i] == before_blocks[i] for i in parts.keys() - ZONE)
    for i, part in after.items():
        if part.get("id") == "701":
            assert not check_forward(i, *ng.mesh(part)) or i not in ZONE
    max_dist, gaps, vertex_error = compare_surface(parts, after, kept)
    assert max(max_dist, vertex_error) <= .001, (max_dist, vertex_error)
    result = {
        "input_sha256": hash_bytes(raw), "sha256": hash_bytes(saved), "parts": len(after),
        "zone_z_m": [-125.5, -106.0],
        "zone_before": len(ZONE), "zone_after": len(kept), "installed_ids": sorted(kept),
        "removed_ids": sorted(removed),
        "max_sampled_starboard_or_port_width_change_mm": 1000 * max_dist,
        "max_3d_vertex_to_opposite_surface_mm": 1000 * vertex_error,
        "coverage_lost_samples": gaps,
    }
    assert gaps == 0, result
    (HERE / "Aft_Check.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
