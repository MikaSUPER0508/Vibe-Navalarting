import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v33_red_seams"))
from repair import (
    BLOCK, BOTTOM_IDS, GROUP, ID, OBJ, UPPER_BASE, check_forward, color,
    hash_bytes, load_reference, make_child, ng, on_edge,
    read, section, side_data, solid, source, verts,
)
from check_inputs import distance_to_mesh

INPUT = HERE / "input_latest.na"
OUTPUT = HERE / "Schlieffen_V34.na"
WATER = 3.0775
ARMOR_LIP = 3.0795
DECK = 5.5
FORE_Z = 102.
TRANSITION = (86.364, 87.06)


def profile_width(v, front, top):
    return float(v[(0 if front else 4) + (3 if top else 1), 0])


def matching_supports(parts, caps):
    extents = [verts(parts[i])[[0, 1, 4, 5]] for i in caps]
    candidates = {}
    for i, p in parts.items():
        if i in caps or p.get("id") != "701":
            continue
        v = verts(p)
        if v[:, 2].min() < 90.14 and v[:, 2].max() > 47.32 and abs(v[:, 0]).max() > 7:
            candidates[i] = v[[2, 3, 6, 7]]
    result = {}
    for cap, points in zip(caps, extents, strict=True):
        distance, support = min(
            (np.linalg.norm(points - upper, axis=1).max(), i) for i, upper in candidates.items())
        assert distance <= .001, (cap, support, distance)
        result[cap] = support
    assert len(set(result.values())) == len(caps)
    return result


def shoulder(parts, green, refs):
    support_edges = side_data(parts, BOTTOM_IDS, WATER)
    exposed = {}
    aft = profile_width(verts(parts[273759]), True, False)
    fore = profile_width(verts(parts[273792]), False, False)
    end_source = section(refs, FORE_Z, np.array([ARMOR_LIP + .0001]))[0]
    for i in green:
        v = verts(parts[i]).copy()
        for a, b in ((0, 1), (4, 5)):
            z = v[b, 2]
            if abs(z - 47.33) < .0003:
                x = aft
            elif abs(z - FORE_Z) < .0003:
                x = fore
            else:
                s = round(z, 3) if abs(z - round(z, 3)) < .0004 else round(z, 5)
                x = section(refs, s, np.array([ARMOR_LIP + .0001]))[0]
                t = np.clip((s - 100.6) / (FORE_Z - 100.6), 0., 1.)
                x += (fore - end_source) * t * t * (3 - 2 * t)
                x = min(on_edge(support_edges, z), x)
            v[[a, b], 0] = [-x, x]
        exposed[i] = v
    return exposed


def taper(x0, x1, d0, d1, t, length):
    return ((2*t**3 - 3*t*t + 1) * x0 + (t**3 - 2*t*t + t) * length * d0
            + (-2*t**3 + 3*t*t) * x1 + (t**3 - t*t) * length * d1)


def merged_deck(parts, caps, refs):
    new = {}
    supports = matching_supports(parts, caps)
    white = side_data(parts, [273784], DECK)

    for cap, support in supports.items():
        patch, hull = verts(parts[cap]), verts(parts[support]).copy()
        hull[[2, 3, 6, 7]] = patch[[2, 3, 6, 7]]
        z = hull[:, 2].min()
        if z >= TRANSITION[1] - .0001:
            # Follow the continuation of the existing white edge. A ray
            # below Y=5.4795 deliberately hits the lower, wider ledge.
            for a, b in ((2, 3), (6, 7)):
                z_e = hull[b, 2]
                upper_hit = section(refs, z_e, np.array([DECK + .00002]))[0]
                locked = on_edge(white, z_e)
                assert abs(upper_hit - locked) < .25, (z_e, upper_hit, locked)
                hull[[a, b], 0] = [-locked, locked]
        new[support] = [hull]

    # Begin the taper in the adjoining hull panel exposed by removing
    # the separate deck. This carries the existing ledge into the blue
    # area along a gradual transition rather than a short hard bend.
    aft = supports[273862]
    mid = supports[273866]
    previous, transition = new[aft][0], new[mid][0]
    start = previous[[5, 7]].copy()
    end = transition[[1, 3]].copy()
    end[1, 0] = on_edge(white, TRANSITION[1])
    upstream = new[supports[273860]][0][7]
    d0 = (start[1, 0] - upstream[0]) / (start[1, 2] - upstream[2])
    d1 = (white[0, 1, 0] - white[0, 0, 0]) / (white[0, 1, 2] - white[0, 0, 2])
    corner = previous[[1, 3]].copy()
    half = .5*(start + corner)
    length = end[1, 2] - start[1, 2]
    for point in (half, corner):
        t = (point[1, 2] - start[1, 2]) / length
        point[1, 0] = taper(start[1, 0], end[1, 0], d0, d1, t, length)
    new[aft] = [solid(start, half, 0), solid(half, corner, 0)]
    new[mid] = [solid(corner, end, 0)]

    # The next unmarked panel retains its upper edge. At its first
    # station, align the single internal knee with the new three-dimensional
    # end chord rather than leaving a small step between the two skins.
    v = new[supports[273874]][0]
    a, b = v[1], v[3]
    lower = verts(parts[273877]).copy()
    upper = verts(parts[273878]).copy()
    x = np.interp(lower[7, 1], [a[1], b[1]], [a[0], b[0]])
    lower[[6, 7], 0] = [-x, x]
    upper[[4, 5], 0] = [-x, x]
    new[273877] = [lower]
    new[273878] = [upper]
    return new, supports


def stern_blocks(parts):
    # Each thin side preserves its outer 4 corners. Form two full-width
    # 701 solids between the port and starboard surfaces.
    def section_from_shell(v, front):
        return v[[0, 1] if front else [4, 5]].copy()
    old_a, old_b = verts(parts[6352]), verts(parts[6354])
    front = section_from_shell(old_a, True)
    join = .5*(section_from_shell(old_a, False) + section_from_shell(old_b, True))
    aft = verts(parts[6356])[[2, 0]]
    return {6352: solid(join, front, 0), 6354: solid(aft, join, 0)}


def patch_xml(raw, parts, overrides, removed):
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    next_id = max(parts) + 1
    replacements, ids = {}, {}
    changed_nodes = {}
    for owner, forms in overrides.items():
        ids[owner] = []
        for k, v in enumerate(forms):
            iid = owner if k == 0 else next_id
            next_id += k > 0
            p = make_child(parts[owner], iid, v, "6B777B")
            p.tail = None
            for child in p:
                child.tail = "\n    " if child is p[-1] else "\n      "
            p.text = "\n      "
            ids[owner].append(iid)
            changed_nodes[iid] = p
        replacements[owner] = eol.join(
            b"    " + ET.tostring(changed_nodes[i], encoding="utf-8").replace(b"\n", eol) for i in ids[owner])

    def apply(match):
        iid = int(ID.search(match[0])[1])
        return b"" if iid in removed else replacements.get(iid, match[0])

    def group(match):
        members = []
        for token in match[2].split(b","):
            if not token.isdigit():
                members.append(token)
                continue
            iid = int(token)
            if iid not in removed:
                members.extend(str(i).encode() for i in ids.get(iid, [iid]))
        return match[1] + b",".join(members) + match[3]

    return GROUP.sub(group, BLOCK.sub(apply, raw)), ids


def skin(tris, abs_y):
    return tris[np.max(abs(tris[:, :, 1] - abs_y), axis=1) < .0001]


def verify(original, final, parts, marks, ids, supports):
    root0, _ = read(original)
    root, after = read(final)
    removed = marks["2994D9"] | {6353, 6355}
    old, new = ({int(ID.search(m[0])[1]): m[0] for m in BLOCK.finditer(raw)} for raw in (original, final))
    assert all(old[i] == new[i] for i in old.keys() - ids.keys() - removed)
    assert set(after) == (set(parts) - removed) | {i for values in ids.values() for i in values}
    assert len(after) == len(new)
    for b, a in zip(root0.findall(".//partGroups/group"), root.findall(".//partGroups/group"), strict=True):
        bef = [int(i) for i in b.get("ids").split(",") if i]
        aft = [int(i) for i in a.get("ids").split(",") if i]
        assert aft == [n for i in bef if i not in removed for n in ids.get(i, [i])]
        assert b.get("primary") == a.get("primary")

    audit = 0
    for i, p in after.items():
        if p.get("id") == "701":
            check_forward(i, *ng.mesh(p))
            audit += 1

    lower = skin(np.concatenate([verts(after[i])[ng.F] for i in BOTTOM_IDS]), WATER)
    contact, shoulder_width = [], []
    for i in marks["00FF00"]:
        v = verts(after[i])
        pre = verts(parts[i])
        for start, end in ((0, 4), (1, 5)):
            for t in np.linspace(0, 1, 11):
                point = v[start]*(1-t) + v[end]*t
                contact.append(distance_to_mesh(lower, point))
                shoulder_width.append(abs(pre[start, 0]*(1-t) + pre[end, 0]*t) - abs(point[0]))
    assert max(contact) <= .001 and min(shoulder_width) >= -.001
    green = sorted((verts(after[i]) for i in marks["00FF00"]), key=lambda v: v[5, 2])
    green_gaps = [np.linalg.norm(a[:4] - b[4:], axis=1).max() for a, b in zip(green, green[1:])]
    assert max(green_gaps) < .001

    filled = sorted((verts(after[i]) for owner in supports.values() for i in ids[owner]),
                    key=lambda v: v[7, 2])
    assert all(abs(v[[2, 3, 6, 7], 1] - DECK).max() < 1e-6 for v in filled)
    joins = [np.linalg.norm(a[:4] - b[4:], axis=1).max() for a, b in zip(filled, filled[1:])]
    assert max(joins) <= .001
    upper_edges = side_data(after, UPPER_BASE, DECK)
    deck_edges = np.array([v[[7, 3]] for v in filled])
    room = [on_edge(deck_edges, z) - on_edge(upper_edges, z) for z in np.linspace(49.93, 87.06, 601)]
    assert min(room) >= -.001, min(room)
    peak = []
    old_peak = []
    white = side_data(after, [273784], DECK)
    for cap in (273868, 273872, 273874):
        a, b = verts(after[supports[cap]]), verts(parts[cap])
        peak.extend(a[j, 0] - on_edge(white, a[j, 2]) for j in (3, 7))
        old_peak.extend(b[j, 0] - on_edge(white, b[j, 2]) for j in (1, 3, 5, 7))
    assert max(abs(np.array(peak))) <= .001
    x_taper = [verts(after[i])[7, 0] for i in ids[supports[273866]]]
    x_taper.append(verts(after[ids[supports[273866]][-1]])[3, 0])
    assert all(a > b for a, b in zip(x_taper, x_taper[1:]))

    left, right = (verts(after[i]) for i in (6352, 6354))
    seam = np.linalg.norm(left[4:] - right[:4], axis=1).max()
    assert seam < .001
    shell_shape = []
    for iid in [6352, 6354]:
        v = verts(after[iid])
        # Sample the pre-existing outside faces of the port and starboard
        # plates against the parent 701's actual native triangles.
        for side, panel in ((1, iid), (-1, iid+1)):
            old_v = verts(parts[panel])
            old_side = old_v[ng.F[[10, 11]] if panel == 6355 else ng.F[[8, 9]]]
            new_side = v[ng.F[[4,5]] if side == 1 else ng.F[[6,7]]]
            for tri in old_side:
                for a in np.linspace(0, 1, 13):
                    for b in np.linspace(0, 1-a, 13):
                        shell_shape.append(distance_to_mesh(new_side, tri[0]*(1-a-b)+tri[1]*a+tri[2]*b))
    assert max(shell_shape) < .001, max(shell_shape)

    return {
        "input_sha256": hash_bytes(original), "sha256": hash_bytes(final), "obj_sha256": hash_bytes(OBJ.read_bytes()),
        "obj": str(OBJ), "obj_scale": 15, "bow": "+Z", "parts": len(after), "verified_forward_701": audit,
        "changes": {k: sorted(v) for k, v in marks.items()}, "removed_ids": sorted(removed),
        "green_belt_contact_max_mm": 1000*max(contact),
        "green_segment_joint_max_mm": 1000*max(green_gaps),
        "green_shoulder_midspan_mm": [1000*float(np.quantile(shoulder_width,.2)), 1000*float(np.quantile(shoulder_width,.8))],
        "red_ridge_original_peak_mm": 1000*max(old_peak),
        "red_ridge_final_peak_mm": 1000*max(peak),
        "blue_taper_half_breadth_m": x_taper,
        "integrated_deck_substitute_ids": supports, "deck_joint_max_mm": 1000*max(joins),
        "deck_wall_max_horizontal_gap_mm": 1000*max(0., -min(room)),
        "solid_stern_iids": [6352, 6354], "solid_stern_joint_max_mm": 1000*seam,
        "solid_stern_outer_change_max_mm": 1000*max(shell_shape),
        "game_runtime_test": False,
    }


def main():
    raw = INPUT.read_bytes()
    _, parts = read(raw)
    refs = source(load_reference())
    shades = ("00FF00", "FF0000", "0000FF", "2994D9", "FFFF00")
    marks = {c: {i for i, p in parts.items() if color(p) == c} for c in shades}
    assert [len(v) for v in marks.values()] == [30, 6, 2, 23, 4], marks
    assert marks["FFFF00"] == {6352, 6353, 6354, 6355}
    full, supports = merged_deck(parts, marks["2994D9"], refs)
    changes = {i: [v] for i, v in shoulder(parts, marks["00FF00"], refs).items()}
    changes.update({i: [verts(parts[i])] for i in marks["FF0000"] | marks["0000FF"]})
    changes.update(full)
    changes.update({i: [v] for i, v in stern_blocks(parts).items()})
    candidate, ids = patch_xml(raw, parts, changes, marks["2994D9"] | {6353, 6355})
    OUTPUT.write_bytes(candidate)
    results = verify(raw, OUTPUT.read_bytes(), parts, marks, ids, supports)
    (HERE / "Verification.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k, v in results.items() if k not in {"integrated_deck_substitute_ids", "changes", "removed_ids"}}, indent=2))


if __name__ == "__main__":
    main()
