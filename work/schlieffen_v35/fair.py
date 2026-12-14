import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v34"))
from build import patch_xml
from repair import BLOCK, ID, check_forward, color, hash_bytes, ng, read, side_data, verts

INPUT = HERE / "input.na"
OUTPUT = HERE / "Schlieffen_V35.na"
MID_Y = 4.28
DECK_Y = 5.5
STATION_TOLERANCE = .0002


def trace(parts, ids, tier):
    pairs = (5, 1) if tier == "bottom" else (7, 3)
    return np.array([verts(parts[i])[list(pairs)] for i in ids])


def point_at(edges, z):
    start = edges[:, 0]
    span = edges[:, 1] - start
    at = np.clip((z - start[:, 2]) / span[:, 2], 0., 1.)
    q = start + at[:, None] * span
    return q[np.argmin(abs(q[:, 2] - z))]


def stations(edges):
    unique = []
    for z in sorted(edges[:, :, 2].ravel()):
        if not unique or z - unique[-1] > STATION_TOLERANCE:
            unique.append(z)
    return np.array(unique)


def step(v):
    t = np.clip(v, 0., 1.)
    return t*t*(3 - 2*t)


def fit(parts, red, green, blue, white):
    red_mesh = verts(parts[next(iter(red))])
    white_base = min(
        (verts(parts[i]) for i in white),
        key=lambda q: (abs(q[:, 1].min() - DECK_Y), q[:, 2].min(), -np.ptp(q[:, 2])),
    )
    start = red_mesh[7]
    white_end = white_base[5]
    assert abs(start[1] - DECK_Y) < 1e-6 and abs(white_end[1] - DECK_Y) < 1e-6
    assert abs(white_end[2] - 87.06) < .001 and np.ptp(white_base[:, 2]) > 14

    all_marked = red | green | blue
    top = sorted(i for i in all_marked if abs(verts(parts[i])[:, 1].min() - MID_Y) < 1e-5)
    lower = []
    end_z = max(verts(parts[i])[:, 2].max() for i in blue)
    for i, part in parts.items():
        if part.get("id") != "701":
            continue
        v = verts(part)
        lo, hi = v.min(axis=0), v.max(axis=0)
        if (abs(hi[1] - MID_Y) < 1e-5 and lo[1] >= 3.45 and lo[0] < -7
                and lo[2] >= start[2] - STATION_TOLERANCE and hi[2] <= end_z + STATION_TOLERANCE):
            lower.append(i)
    assert set(top + lower) & all_marked == all_marked
    assert not (set(top + lower) & white)

    lower_edges = trace(parts, lower, "bottom")
    middle_edges = trace(parts, lower, "top")
    upper_edges = trace(parts, top, "top")
    z_nodes = stations(middle_edges)
    assert abs(z_nodes[0] - start[2]) < STATION_TOLERANCE and abs(z_nodes[-1] - end_z) < STATION_TOLERANCE

    def upper_x(z):
        return np.interp(z, [start[2], white_end[2]], [start[0], white_end[0]])

    knees = []
    for z in z_nodes:
        inner = point_at(lower_edges, z)
        old = point_at(middle_edges, z)
        outer = point_at(upper_edges, z)
        x = upper_x(z) if z <= white_end[2] else outer[0]
        chord = np.interp(MID_Y, [inner[1], outer[1]], [inner[0], x])
        # Follow the flatter section as it approaches the white edge, then
        # return gradually to the fixed, existing forward section.
        w = .85 * step((z - start[2]) / (white_end[2] - start[2]))
        w *= 1. - step((z - 96.5) / (end_z - 96.5))
        knees.append(old[0] + w*(chord - old[0]))

    changes = {}
    for i in top + lower:
        v = verts(parts[i]).copy()
        for a, b in ((0, 1), (2, 3), (4, 5), (6, 7)):
            x, y, z = v[b]
            if abs(y - MID_Y) <= 1e-5:
                # Use the same interpolated width at the top pieces' extra
                # station with no corresponding split in the piece below.
                x = np.interp(z, z_nodes, knees)
            if i in red | green and abs(y - DECK_Y) <= 1e-5:
                x = upper_x(z)
            v[[a, b], 0] = [-x, x]
        changes[i] = [v]
    # The shelf at Z=90.13 introduces a 20.5 mm top strip again. Put its
    # lower corner on the new full-height chord at that same end section.
    a, b = changes[273782][0][[1, 3]]
    shorter = changes[273877][0]
    trim = verts(parts[273878]).copy()
    x = np.interp(shorter[7, 1], [a[1], b[1]], [a[0], b[0]])
    shorter[[6, 7], 0] = [-x, x]
    trim[[4, 5], 0] = [-x, x]
    changes[273878] = [trim]
    return changes, (start, white_end, top, lower, z_nodes)


def angular_change(points):
    slopes = np.diff(points[:, 0]) / np.diff(points[:, 2])
    return float(np.max(abs(np.diff(np.degrees(np.arctan(slopes))))))


def check(raw, saved, parts, changes, white, data):
    _, after = read(saved)
    before_blocks, after_blocks = (
        {int(ID.search(m[0])[1]): m[0] for m in BLOCK.finditer(data)} for data in (raw, saved))
    assert set(parts) == set(after)
    assert all(before_blocks[i] == after_blocks[i] for i in parts.keys() - changes.keys())
    assert all(before_blocks[i] == after_blocks[i] for i in white)
    assert BLOCK.sub(b"", raw) == BLOCK.sub(b"", saved)
    forward = 0
    for i, p in after.items():
        if p.get("id") == "701":
            check_forward(i, *ng.mesh(p))
            forward += 1

    start, finish, top, lower, z_nodes = data
    old_top = trace(parts, top, "top")
    final_top = trace(after, top, "top")
    old_low, final_low = trace(parts, lower, "bottom"), trace(after, lower, "bottom")
    old_middle, final_middle = trace(parts, lower, "top"), trace(after, lower, "top")
    assert np.array_equal(old_low, final_low)

    # Verify every upper part's middle seam against the adjacent lower
    # side segment in 3D, including the station with a shared long edge.
    distances = []
    for i in top:
        for sign, pair in ((1, [5, 1]), (-1, [4, 0])):
            expected = final_middle * [sign, 1, 1]
            v = verts(after[i])[pair]
            for fraction in np.linspace(0, 1, 21):
                pt = v[0]*(1-fraction) + v[1]*fraction
                distances.append(np.linalg.norm(pt - point_at(expected, pt[2])))
    for row in (top, lower):
        ordered = sorted((verts(after[i]) for i in row), key=lambda q:q[5, 2])
        for a, b in zip(ordered, ordered[1:]):
            # Upper parts meet a separately built thin edge past Z=90.13.
            # Compare the end sections at matching heights on these joints.
            if abs(a[3, 1] - b[7, 1]) <= 1e-5:
                distances.extend(np.linalg.norm(a[:4] - b[4:], axis=1))
            else:
                distances.extend(np.linalg.norm(a[:2] - b[4:6], axis=1))
                for va, vb in ((a[[0, 2]], b[[4, 6]]), (a[[1, 3]], b[[5, 7]])):
                    if va[1, 1] < vb[1, 1]:
                        va, vb = vb, va
                    x = np.interp(vb[1, 1], va[:, 1], va[:, 0])
                    distances.append(np.linalg.norm([x - vb[1, 0], va[1, 2] - vb[1, 2]]))
    assert max(distances) <= .001, max(distances)

    deck = stations(final_top)
    straight_z = deck[(deck > start[2] + STATION_TOLERANCE) & (deck < finish[2] - STATION_TOLERANCE)]
    straight_z = np.r_[start[2], straight_z, finish[2]]
    aligned = np.array([point_at(final_top, z) for z in straight_z])
    baseline = np.array([point_at(old_top, z) for z in straight_z])
    slope = (finish[0] - start[0])/(finish[2] - start[2])
    straightness = max(abs(aligned[:, 0] - (start[0] + slope * (aligned[:, 2] - start[2]))))
    assert straightness < .00001 and np.linalg.norm(aligned[-1] - finish) < .001
    assert np.all(np.diff(aligned[:, 0]) < 0)
    support = side_data(after, (1334, 70000, 70001, 270039), DECK_Y)
    free_width = [point_at(final_top, z)[0] - point_at(support, z)[0]
                  for z in np.linspace(start[2], finish[2], 201)]
    assert min(free_width) >= -.001

    flank = np.array([verts(parts[273839])[7], verts(parts[273781])[3]])
    before_angle = angular_change(np.vstack([flank[0], baseline, flank[1]]))
    after_angle = angular_change(np.vstack([flank[0], aligned, flank[1]]))
    assert after_angle < before_angle

    def side_knee(lows, middles, uppers):
        results = []
        for z in z_nodes[(z_nodes >= finish[2] - STATION_TOLERANCE) & (z_nodes <= 99.2 + STATION_TOLERANCE)]:
            a, b, c = (point_at(track, z) for track in (lows, middles, uppers))
            angles = np.degrees(np.arctan2(np.diff([a[0], b[0], c[0]]), np.diff([a[1], b[1], c[1]])))
            results.append(abs(angles[0] - angles[1]))
        return float(max(results))

    return {
        "input_sha256": hash_bytes(raw), "sha256": hash_bytes(saved), "parts": len(after),
        "unchanged_white_ids": sorted(white), "changed_ids": sorted(changes),
        "checked_701_forward": forward, "start_and_end_z_m": [float(start[2]), float(finish[2])],
        "linear_taper_mm_per_meter_per_side": -1000*slope,
        "max_deck_line_deviation_mm": 1000*straightness,
        "largest_deck_turn_change_deg_before_after": [before_angle, after_angle],
        "blue_section_knee_deg_before_after": [
            side_knee(old_low, old_middle, old_top), side_knee(final_low, final_middle, final_top)],
        "max_3d_seam_mm": 1000*max(distances),
        "max_forecastle_footprint_gap_mm": 1000 * max(0., -min(free_width)),
        "game_runtime_test": False,
    }


def main():
    raw = INPUT.read_bytes()
    _, parts = read(raw)
    red, green, blue, white = (
        {i for i, p in parts.items() if color(p) == shade}
        for shade in ("FF0000", "00FF00", "0000FF", "E2E2E2")
    )
    assert len(red) == 1 and len(green) == 8 and len(blue) == 22 and len(white) == 4
    changes, data = fit(parts, red, green, blue, white)
    candidate, _ = patch_xml(raw, parts, changes, set())
    OUTPUT.write_bytes(candidate)
    result = check(raw, OUTPUT.read_bytes(), parts, changes, white, data)
    (HERE / "Verification.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
