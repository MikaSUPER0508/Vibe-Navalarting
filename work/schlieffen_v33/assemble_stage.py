from collections import defaultdict
import json
import xml.etree.ElementTree as ET

import numpy as np
from shapely import LineString, box

from build_forward_collars import full_width
from build_soft_patch import native_corners
from check_inputs import BOW_IDS, STAGE, load_reference, ng, ray_x
from check_remaining_constraints import lower_edges
from fit_sections import LOWER_LIP, TOP_LIP, source_surfaces
from survey_source import STATIONS
from upper_neighbors import UPPER_IDS, arrange, chart_faces, close_upper_contacts

BOTTOM, LOW_OUT = 3.077502, LOWER_LIP - 0.00002
UPPER_START = 89.100


def points_on(parts, axis, value, order_axis):
    points = {}
    for part in parts:
        v, _ = ng.mesh(part)
        for p in v[(v[:, 0] > 0) & np.isclose(v[:, axis], value, rtol=0, atol=1e-8)]:
            points.setdefault(round(p[order_axis], 8), p)
    ordered = np.array([points[k] for k in sorted(points)])
    return ordered[np.r_[True, np.diff(ordered[:, order_axis]) > 5e-8]]


def encode(corners):
    return ng.make_vertex_hull(1, corners, color="6B777B", armor=16, decimals=9)


def edge_shell(z, y0, y1, x0, x1):
    return [encode(native_corners(z[i], z[i+1], y0, y1,
                                  [(x0[i], x1[i]), (x0[i+1], x1[i+1])]))
            for i in range(len(z)-1)]


def skin_x(skin, y, z):
    return np.array([max(ray_x(skin, y, zz)) for zz in z])


def lower_shell(soft, rest, skin):
    low = points_on(soft, 1, LOWER_LIP, 2)
    old_edges = [edge for _, side, edge in lower_edges(rest) if side == 1]
    z = set(low[:, 2].round(8))
    for e in old_edges:
        z.update(p for p in e[:, 2].round(8) if STATIONS[0] <= p <= STATIONS[-1])
    z = np.array(sorted(z))
    z = z[np.r_[True, np.diff(z) > 1e-5]]
    at_old = []
    for zz in z:
        options = [np.interp(zz, e[:, 2], e[:, 0]) for e in old_edges
                   if e[0, 2]-0.0004 <= zz <= e[1, 2]+0.0004]
        if not options:
            raise ValueError(f"Uncovered lower seam at {zz}")
        at_old.append(np.mean(options))
    out_x = skin_x(skin, LOW_OUT, z)
    in_x = np.interp(z, low[:, 2], low[:, 0])
    return (edge_shell(z, BOTTOM, LOW_OUT, at_old, out_x)
            + edge_shell(z, LOW_OUT, LOWER_LIP, out_x, in_x))


def upper_shell(soft, skin, parts):
    rim = points_on(soft, 1, TOP_LIP, 2)
    rim = rim[rim[:, 2] >= UPPER_START - 1e-7]
    levels = np.linspace(TOP_LIP, 5.5, 5)
    a, b = skin.reshape(-1, 3), np.roll(skin, -1, axis=1).reshape(-1, 3)
    cuts = set(rim[:, 2].round(8))
    for y in levels:
        crosses = (np.minimum(a[:, 1], b[:, 1]) < y) & (np.maximum(a[:, 1], b[:, 1]) > y)
        aa, bb = a[crosses], b[crosses]
        zz = aa[:, 2] + (bb[:, 2] - aa[:, 2]) * (y - aa[:, 1]) / (bb[:, 1] - aa[:, 1])
        cuts.update(float(z) for z in zz.round(8) if UPPER_START < z < 90.13)
    z = np.array(sorted(cuts))
    z = z[np.r_[True, np.diff(z) > 1e-5]]
    width = [np.interp(z, rim[:, 2], rim[:, 0])] + [skin_x(skin, y, z) for y in levels[1:]]
    # Preserve the original end-face interfaces of the four existing upper pieces.
    for iid in UPPER_IDS:
        element, _ = ng.mesh(parts[iid])
        for x, y, station in element[(element[:, 0] > 0) & np.isclose(element[:, 1], 5.5)]:
            indices = np.isclose(z, station, atol=1e-8, rtol=0)
            width[-1][indices] = x
    split = np.flatnonzero(np.isclose(z, 90.13, rtol=0, atol=1e-8))[0]
    result = [p for i, (low, high) in enumerate(zip(levels, levels[1:]))
              for p in edge_shell(z[split:], low, high, width[i][split:], width[i+1][split:])]
    before = z[:split+1]
    boundary = [(TOP_LIP, zz) for zz in before]
    boundary.extend((y, before[-1]) for y in levels[1:-1])
    boundary.extend((5.5, zz) for zz in before[::-1])
    boundary.extend((y, before[0]) for y in levels[-2:0:-1])
    domain = box(TOP_LIP, before[0], 5.5, before[-1])
    guides = [LineString([u[1:], v[1:]]).intersection(domain) for u, v in zip(a, b)]
    guides = [guide for guide in guides if guide.length > 1e-8]

    def transition_width(q):
        profile = np.array([max(ray_x(skin, y, zz)) for y, zz in q])
        at_top = np.isclose(q[:, 0], 5.5, atol=1e-8, rtol=0)
        profile[at_top] = np.interp(q[at_top, 1], before, width[-1][:split+1])
        return profile

    for quad in chart_faces(boundary, guides):
        result.extend(encode(corners) for corners in arrange(quad, transition_width))
    early = np.array([87.06, 88.08, UPPER_START])
    for low, high in zip(levels, levels[1:]):
        # Under the real horizontal ledge the original inboard wall is straight.
        widths = np.full(len(early), 9.7695)
        result.extend(edge_shell(early, low, high, widths, widths))
    return result


def fan_contact(far, seam, reversing=False):
    if len(seam) % 2 != 0:
        raise ValueError("Contact requires an odd count of outer edges to preserve the far face")
    groups = [full_width(far[0], seam[j + 2], seam[j + 1], seam[j])
              for j in range(0, len(seam)-2, 2)]
    groups.append(full_width(far[0], far[1], seam[-1], seam[-2]))
    return [encode(np.array(v)[[4, 5, 6, 7, 0, 1, 2, 3]] if reversing else v) for v in groups]


def far_corners(part, z):
    v, _ = ng.mesh(part)
    return sorted(v[(v[:, 0] > 0) & np.isclose(v[:, 2], z, rtol=0, atol=1e-7)], key=lambda p: p[1])


def patch_candidate():
    skin = source_surfaces(load_reference())[1]
    soft = ET.parse(STAGE / "aligned_soft_shell_working.na").findall("./ship/part")
    original = ET.parse(STAGE / "all_contacts_working.na")
    ship = original.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    lower = lower_shell(soft, list(parts.values()), skin)
    untouched = {int(p.get("instanceId")): p for p in ET.parse(STAGE / "input_v31.na").findall("./ship/part")}
    top = upper_shell(soft, skin, untouched)
    upper_contacts = close_upper_contacts(untouched, points_on(top, 1, 5.5, 2), skin)
    fore = points_on(soft + lower + top, 2, STATIONS[-1], 1)
    aft = points_on(soft, 2, STATIONS[0], 1)
    split = min(range(1, len(fore) - 2, 2), key=lambda i: abs(fore[i, 1] - 4.28))
    close = min(range(1, len(aft), 2), key=lambda i: abs(aft[i, 1] - 5.39))
    assert abs(fore[split, 1] - 4.28) <= 1e-7
    assert abs(aft[close, 1] - 5.39) <= 1e-7
    changes = {
        270027: fan_contact(far_corners(parts[270027], 99.2), fore[:split+1]),
        270028: fan_contact(far_corners(parts[270028], 99.2), fore[split:]),
        1237: fan_contact(far_corners(parts[1237], 33.68), aft[:close+1], reversing=True),
    }
    print("end samples", len(fore), len(aft), "splits", fore[split].tolist(), aft[close].tolist())
    new = defaultdict(list)
    counter = max(parts) + 1
    region = {"soft": [], "lower": [], "upper": [], "ends": [], "upper_contacts": {}}
    for label, band in (("soft", soft), ("lower", lower), ("upper", top)):
        for p in band:
            z = float(p.find("position").get("z"))
            p.set("instanceId", str(counter))
            new[270473 if z < 40.145 else 270475].append(p)
            region[label].append(counter)
            counter += 1
    for old, collar in changes.items():
        for p in collar:
            p.set("instanceId", str(counter))
            new[old].append(p)
            region["ends"].append(counter)
            counter += 1
    for old, collar in upper_contacts.items():
        region["upper_contacts"][str(old)] = []
        for p in collar:
            p.set("instanceId", str(counter))
            new[old].append(p)
            region["upper_contacts"][str(old)].append(counter)
            counter += 1
    replaced = BOW_IDS | changes.keys() | upper_contacts.keys()
    for old in replaced:
        index = list(ship).index(parts[old])
        ship.remove(parts[old])
        for j, p in enumerate(new[old]):
            ship.insert(index+j, p)
    for group in original.findall(".//partGroups/group"):
        current = [int(i) for i in group.get("ids").split(",") if i]
        if not replaced.intersection(current):
            continue
        ids = [str(i) for i in current if i not in replaced]
        for i in current:
            ids.extend(p.get("instanceId") for p in new[i])
        group.set("ids", ",".join(ids))
        if int(group.get("primary")) in replaced:
            group.set("primary", ids[0])
    output = STAGE / "assembled_stage_working.na"
    original.write(output, encoding="utf-8")
    verify_scope(output, parts, replaced, region)


def verify_scope(path, before, replaced, region):
    read = ET.parse(path).findall("./ship/part")
    result = {int(p.get("instanceId")): p for p in read}
    assert len(result) == len(read)
    for iid, part in before.items():
        if iid not in replaced:
            assert ET.tostring(result[iid]) == ET.tostring(part), iid
        else:
            assert iid not in result
    bad_vol, bad_fwd, bad_normal = [], [], []
    for iid, part in result.items():
        if part.get("id") != "701":
            continue
        vertices, faces = ng.mesh(part)
        if ng.volume(vertices, faces) <= 0:
            bad_vol.append(iid)
        if vertices[:4, 2].mean() <= vertices[4:, 2].mean():
            bad_fwd.append(iid)
        f = vertices[faces[:2]]
        if (np.cross(f[:, 1] - f[:, 0], f[:, 2] - f[:, 0])[:, 2] <= 0).any():
            bad_normal.append(iid)
    print("region sizes", {k: len(v) for k, v in region.items()})
    print("parts", len(read), "bad vol", bad_vol, "bad fwd", bad_fwd, "bad ABCD normal", bad_normal)
    (STAGE / "assembly_layout.json").write_text(json.dumps(region), encoding="utf-8")


if __name__ == "__main__":
    patch_candidate()
