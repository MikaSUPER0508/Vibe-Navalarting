import argparse
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / name) for name in ("schlieffen_v33", "schlieffen_v33_refit")]
from check_inputs import OBJ, load_reference, ng
from fit_sections import ray_x_batch
from survey_marks import source

INPUT = HERE / "input.na"
OUTPUT = HERE / "Schlieffen_V33_Red_Seam_Fix.na"
INPUT_HASH = "2365b05d0aa2d5e4dfad331cff9f325030cf1ed5c934a5b807c04656936eeeff"
BLOCK = re.compile(rb"    <part(?=\s)[^>]*>.*?</part>", re.S)
ID = re.compile(rb'\binstanceId="(\d+)"')
GROUP = re.compile(rb'(<group\b[^>]*?\bids=")([^"]*)(")')
BOTTOM_IDS = [*range(790, 805), *range(11911, 11915), *range(11921, 11927), 7434, 7435, 7436]
WHITE_BASE = {273784, 273788, 273789, 1419}
UPPER_BASE = (1278, 1286, 1296, 1306, 1316, 1324, 1334, 70000, 70001, 270039)
DECK_START, DECK_END = 49.93, 87.06
WATER_Y, DECK_Y = 3.0775, 5.5
SHELL_BENDS = (48.13, 60.87, 64.96, 82.11, 89.104, 90.13, 98.41)


def hash_bytes(data):
    return hashlib.sha256(data).hexdigest()


def color(part):
    return part.find("color").get("hex")


def read(raw):
    root = ET.fromstring(raw)
    return root, {int(p.get("instanceId")): p for p in root.findall("./ship/part")}


def verts(part):
    return ng.mesh(part)[0]


def check_forward(iid, v, faces):
    abc = v[faces[:2]]
    normals = np.cross(abc[:, 1] - abc[:, 0], abc[:, 2] - abc[:, 0])
    active = normals[np.linalg.norm(normals, axis=1) > 1e-12]
    assert len(active) and (active[:, 2] > 0).all(), iid
    assert v[:4, 2].mean() > v[4:, 2].mean() and ng.volume(v, faces) > 0, iid
    return len(active) < 2


def side_data(parts, ids, y, sign=1):
    """Return chords on the outer edge of a horizontal part interface."""
    edges = []
    for iid in ids:
        v = verts(parts[iid])
        q = v[(sign * v[:, 0] > 0) & (np.abs(v[:, 1] - y) < 1e-4)]
        assert len(q) == 2, (iid, y, q)
        edges.append(q[np.argsort(q[:, 2])])
    return np.array(edges)


def on_edge(edges, z):
    """Project along Z, allowing the source save's submillimetre station rounding."""
    z0, z1 = edges[:, 0, 2], edges[:, 1, 2]
    u = np.clip((z - z0) / (z1 - z0), 0., 1.)
    sample = edges[:, 0] + u[:, None] * (edges[:, 1] - edges[:, 0])
    distance = abs(sample[:, 2] - z)
    return float(np.mean(sample[distance <= distance.min() + 1e-5, 0]))


def section(refs, z, heights):
    samples = []
    for triangles in refs.values():
        use = (triangles[:, :, 2].min(axis=1) <= z + 1e-8)
        use &= triangles[:, :, 2].max(axis=1) >= z - 1e-8
        samples.append(ray_x_batch(triangles[use], np.c_[heights, np.full(len(heights), z)]))
    values = np.mean(samples, axis=0)
    if not np.isfinite(values).all():
        raise ValueError(f"OBJ does not cover requested heights at Z={z}: {values}")
    return values


def smoothstep(u):
    u = np.clip(u, 0., 1.)
    return u * u * (3. - 2. * u)


def shell_profile(z, refs, lower, white, upper, aft_wall, aft_cap):
    low_bend = np.interp(z, [47.33, 63.35, 77.11333, 82.46, 87.06, 110.],
                        [3.60, 3.72, 3.74, 3.48, 3.47, 3.50])
    cap_base = np.interp(z, [47.33, DECK_START, 52.2, 110.],
                        [5.39, 5.39, 5.4795, 5.4795])
    ys = np.array([WATER_Y, low_bend, 4.28, cap_base, DECK_Y])
    x = section(refs, z, ys)
    x[0] = on_edge(lower, z)

    if z <= DECK_START:
        x[-1] = on_edge(aft_cap, z)
    elif z < DECK_END:
        # Before the white plates, the existing walls sit on a deck ledge.
        # Take the lip just below the OBJ's horizontal decking and keep the
        # full-width structural top under the entire upper wall.
        lip = section(refs, z, np.array([5.479]))[0]
        x[-1] = max(lip, on_edge(upper, z))
        u = smoothstep((z - 86.364) / (DECK_END - 86.364))
        x[-1] = (1. - u) * x[-1] + u * on_edge(upper, z)
        u = 1. - smoothstep((z - DECK_START) / (52.2 - DECK_START))
        x[-1] += u * (on_edge(aft_cap, DECK_START) - max(
            section(refs, DECK_START, np.array([5.479]))[0], on_edge(upper, DECK_START)
        ))
        x[-1] = max(x[-1], on_edge(upper, z))
    else:
        locked = on_edge(white, z)
        # Below the real deck lip, follow the OBJ. Forward of the lip fade
        # the source-to-save difference into the upper band to meet the
        # immutable white face without introducing a shelf at the seam.
        difference = locked - x[-1]
        blend = smoothstep((z - 88.21) / (90.13 - 88.21))
        x[3] += blend * difference * .985
        x[-1] = locked

    if z == 47.33:
        x[1:4] = np.interp(ys[1:4], aft_wall[:, 1], aft_wall[:, 0])
    elif z == 110.:
        # The unmarked forward continuation is one face per band. Match
        # its actual straight edges at every point of the subdivided end.
        x[1:4] = np.interp(ys[1:4], [WATER_Y, 4.28, DECK_Y],
                           [x[0], 6.49527, x[-1]])

    return np.c_[x, ys, np.full(5, z)]


def solid(aft, front, j):
    def end(point):
        pair = point[j:j+2]
        return np.array([pair[0] * [-1, 1, 1], pair[0], pair[1] * [-1, 1, 1], pair[1]])
    return np.vstack((end(front), end(aft)))


def station_values(values):
    # Prefer the editor's nominal station when an immutable end was rounded.
    result = []
    for z in sorted(round(float(z), 5) for z in values):
        if result and z - result[-1] < .0005:
            continue
        result.append(z)
    return result


def make_child(original, iid, world, material):
    fresh = ng.make_vertex_hull(iid, world, color=material, decimals=7)
    clone = ET.fromstring(ET.tostring(original))
    clone.set("instanceId", str(iid))
    clone.find("color").set("hex", material)
    for key in ("vertexData", "position", "rotation", "scale"):
        node = clone.find(key)
        node.attrib.update(fresh.find(key).attrib)
    return clone


def build(raw, parts, red, refs):
    lower = side_data(parts, BOTTOM_IDS, WATER_Y)
    lower_port = side_data(parts, BOTTOM_IDS, WATER_Y, -1)
    white = side_data(parts, sorted(WHITE_BASE), DECK_Y)
    upper = side_data(parts, UPPER_BASE, DECK_Y)
    aft_cap = side_data(parts, [1276], DECK_Y)
    aft_wall = verts(parts[273759])[[1, 3]]
    old = {iid: verts(parts[iid]) for iid in red}
    hull = red - {1276, 1278}
    stations = {47.33, DECK_START, DECK_END, 110., 86.364}
    for z in [*SHELL_BENDS, *lower[:, :, 2].ravel()]:
        if 47.3305 < z < 109.9995:
            stations.add(round(float(z), 5))
    for iid in hull:
        v = old[iid]
        stations.add(round(v[:4, 2].mean(), 5))
        stations.add(round(v[4:, 2].mean(), 5))
    stations = station_values(stations)
    # Retain the exact reference of the legacy station that was rounded in
    # a lower part to millimetres. It is a separate point only above 1 mm.
    shapes = {z: shell_profile(z, refs, lower, white, upper, aft_wall, aft_cap) for z in stations}
    bounds = {iid: (old[iid].min(axis=0), old[iid].max(axis=0)) for iid in hull}
    children = defaultdict(list)
    panels = []
    next_id = max(parts) + 1

    def emit(owner, v, status):
        nonlocal next_id
        iid = owner if not children[owner] else next_id
        next_id += iid == next_id
        material = "727D81" if owner == 1276 else "6B777B"
        part = make_child(parts[owner], iid, v, material)
        children[owner].append(part)
        panels.append((iid, owner, status))

    for z0, z1 in zip(stations, stations[1:]):
        a, b = shapes[z0], shapes[z1]
        middle = (z0 + z1) * .5
        for j in range(4):
            y = (a[j:j+2, 1] + b[j:j+2, 1]).mean() * .5
            if j == 3 and middle < DECK_START:
                owner = 1276
            else:
                owners = [i for i, (lo, hi) in bounds.items() if lo[2] < middle < hi[2]]
                owner = min(owners, key=lambda i: abs(np.clip(y, bounds[i][0][1], bounds[i][1][1]) - y))
            emit(owner, solid(a, b, j), (z0, z1, j))

    # Fit the marked piece of the upper forecastle between the adjoining
    # fixed wall sections. The top and floor stay on their native heights.
    ends = [old[1278][[5, 7]], old[1278][[1, 3]]]
    z0, z1 = (end[0, 2] for end in ends)
    axis = [z0, 48.13, z1]
    mid = ends[0] + (ends[1] - ends[0]) * ((axis[1] - z0) / (z1 - z0))
    mid[1, 0] = section(refs, axis[1], np.array([mid[1, 1]]))[0]
    emit(1278, solid(ends[0], mid, 0), "upper")
    emit(1278, solid(mid, ends[1], 0), "upper")
    assert set(children) == red, (set(children) - red, red - set(children))

    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    def replace_part(match):
        original = match[0]
        iid = int(ID.search(original)[1])
        if iid not in red:
            return original
        rendered = []
        for part in children[iid]:
            part.tail = None
            for node in part:
                node.tail = "\n    " if node is part[-1] else "\n      "
            part.text = "\n      "
            rendered.append(b"    " + ET.tostring(part, encoding="utf-8").replace(b"\n", eol))
        return eol.join(rendered)

    def extend_groups(match):
        members = []
        for member in match[2].split(b","):
            members.append(member)
            if member.isdigit():
                members.extend(p.get("instanceId").encode() for p in children.get(int(member), ())[1:])
        return match[1] + b",".join(members) + match[3]

    candidate = GROUP.sub(extend_groups, BLOCK.sub(replace_part, raw))
    return candidate, panels, stations, lower, lower_port, white, upper


def point_line_distance(point, edges):
    base = edges[:, 0]
    d = edges[:, 1] - base
    t = np.clip(((point - base) * d).sum(axis=1) / (d*d).sum(axis=1), 0., 1.)
    return float(np.min(np.linalg.norm(base + t[:, None] * d - point, axis=1)))


def validation(raw, candidate, parts, red, refs, panels, stations, lower, lower_port, white, upper):
    input_blocks = {int(ID.search(m[0])[1]):m[0] for m in BLOCK.finditer(raw)}
    output_blocks = {int(ID.search(m[0])[1]):m[0] for m in BLOCK.finditer(candidate)}
    root, after = read(candidate)
    assert len(after) == len(output_blocks) and len(after) == len(parts) - len(red) + len(panels)
    assert all(before == output_blocks[iid] for iid, before in input_blocks.items() if iid not in red)
    parent = {iid: owner for iid, owner, _ in panels}
    original_groups = ET.fromstring(raw).findall(".//partGroups/group")
    for bg, ag in zip(original_groups, root.findall(".//partGroups/group"), strict=True):
        before_ids = list(map(int, bg.get("ids").split(",")))
        after_ids = list(map(int, ag.get("ids").split(",")))
        assert bg.get("primary") == ag.get("primary")
        assert set(after_ids) == set(before_ids) | {i for i, p in parent.items() if p in before_ids}

    actual = {}
    audited = 0
    triangular_front = []
    for iid, part in after.items():
        if part.get("id") != "701":
            continue
        v, f = ng.mesh(part)
        if check_forward(iid, v, f):
            assert iid not in parent
            triangular_front.append(iid)
        audited += 1
        if iid in parent:
            actual[iid] = v
            orig = parts[parent[iid]]
            assert (part.get("ignorePhysics"), part.find("armor").attrib) == (
                orig.get("ignorePhysics"), orig.find("armor").attrib)
            assert np.allclose(v[:, 0], -v[[1, 0, 3, 2, 5, 4, 7, 6], 0], atol=1e-6)

    bands = {status: actual[iid] for iid, _, status in panels if status != "upper"}
    seams, bottom, white_joint, deck_gaps = [], [], [], []
    tops = []
    for z0, z1 in zip(stations, stations[1:]):
        for j in range(4):
            v = bands[z0, z1, j]
            if j:
                below = bands[z0, z1, j-1]
                seams.extend(np.linalg.norm(v[[0, 1, 4, 5]] - below[[2, 3, 6, 7]], axis=1))
            k = stations.index(z0)
            if k:
                previous = bands[stations[k-1], z0, j]
                seams.extend(np.linalg.norm(previous[:4] - v[4:], axis=1))
            if j == 0:
                for i, edges in [(1, lower), (5, lower), (0, lower_port), (4, lower_port)]:
                    bottom.append(point_line_distance(v[i], edges))
            if j == 3:
                tops.append(v[[3, 7]])
                if z0 >= DECK_END:
                    white_joint.extend(point_line_distance(v[i], white) for i in (3, 7))

    for edge in upper:
        for z in np.linspace(edge[0, 2], edge[1, 2], 129):
            if not DECK_START <= z <= DECK_END:
                continue
            upper_x = on_edge(np.array([edge]), z)
            deck_x = on_edge(np.array(tops), z)
            deck_gaps.append(max(0., upper_x - deck_x))

    before_error = exterior_error([verts(parts[i]) for i in sorted(red - {1276, 1278})], refs)
    after_error = exterior_error(list(bands.values()), refs)
    checks = {
        "input_sha256": hash_bytes(raw), "sha256": hash_bytes(candidate),
        "obj_path": str(OBJ), "obj_sha256": hash_bytes(OBJ.read_bytes()),
        "obj_transform": {"scale": 15, "translation": [0, 0, 0], "bow": "+Z"},
        "original_parts": len(parts), "result_parts": len(after),
        "red_original_ids": sorted(red), "white_unchanged": sum(color(p) == "E2FFFF" for p in parts.values()),
        "other_parts_byte_identical": len(parts) - len(red), "forward_positive_701": audited,
        "preserved_701_with_triangular_abcd": triangular_front,
        "replacement_ids_by_original": {p: [i for i, owner, _ in panels if owner == p] for p in sorted(red)},
        "max_red_seam_mm": 1000 * max(seams), "max_lower_join_mm": 1000 * max(bottom),
        "max_white_undercut_join_mm": 1000 * max(white_joint),
        "forecastle_floor_max_horizontal_gap_mm": 1000 * max(deck_gaps),
        "forecastle_floor_height_y_m": DECK_Y,
        "obj_horizontal_outer_skin_error_before_mm": before_error,
        "obj_horizontal_outer_skin_error_after_mm": after_error,
        "game_tested": False,
    }
    assert max(seams + bottom + white_joint + deck_gaps) <= .001, checks
    return checks


def exterior_error(meshes, refs):
    samples = []
    for v in meshes:
        u, w = np.meshgrid(np.linspace(.07, .93, 9), np.linspace(.07, .93, 9))
        uv = np.c_[u.ravel() * (1 - w.ravel()), w.ravel(), (1 - u.ravel()) * (1-w.ravel())]
        for sign, faces in ((1, ng.F[[4, 5]]), (-1, ng.F[[6, 7]])):
            q = np.concatenate([uv @ v[f] for f in faces])
            # Evaluate the comparable hull side below the deck's horizontal
            # bevel. The deck and immutable upper-wall joint are checked apart.
            q = q[(q[:, 1] < 5.385) & (q[:, 1] > 3.085)]
            if not len(q):
                continue
            triangles = refs[sign]
            corner = triangles[:, :, 2]
            near = triangles[(corner.min(axis=1) <= q[:, 2].max()) & (corner.max(axis=1) >= q[:, 2].min())]
            width = ray_x_batch(near, q[:, 1:])
            samples.extend(abs(q[:, 0]*sign - width) * 1000)
    return {"median": float(np.median(samples)), "p95": float(np.quantile(samples, .95)), "max": float(max(samples))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--sha256", default=INPUT_HASH)
    args = parser.parse_args()
    raw = args.input.read_bytes()
    assert hash_bytes(raw) == args.sha256
    _, parts = read(raw)
    red = {i for i, part in parts.items() if color(part) == "FF0000"}
    assert len(red) == 33 and all(parts[i].get("id") == "701" for i in red)
    refs = source(load_reference())
    # Alignment landmarks on the immutable lower hull. Source is native
    # +Z in this save, with OBJ coordinates multiplied by exactly 15.
    for z, x, y in ((47.33, 14.11902, WATER_Y), (87.06, 9.3299, WATER_Y), (110., 6.14705, WATER_Y)):
        assert abs(section(refs, z, np.array([y]))[0] - x) < .005
    candidate, *layout = build(raw, parts, red, refs)
    OUTPUT.write_bytes(candidate)
    verified = validation(raw, OUTPUT.read_bytes(), parts, red, refs, *layout)
    verified["input_file"] = str(args.input.resolve())
    (HERE / "verification.json").write_text(json.dumps(verified, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in verified.items() if k not in {"red_original_ids", "replacement_ids_by_original"}}, indent=2))


if __name__ == "__main__":
    main()
