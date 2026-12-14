import json
import re
from pathlib import Path

import numpy as np

from repair import BLOCK, HERE, ID, OUTPUT, check_forward, color, hash_bytes, ng, read, verts

FINAL = HERE / "Schlieffen_V33_Red_Seams_Barbette_2p2m.na"
RINGS = [(270317, 78.68025), (270425, 57.68025), (270389, -45.32025), (270353, -86.31975)]
THICKNESS = 2.2
VERTEX = re.compile(rb"<vertexData\b[^>]*/>")


def modify(raw, parts):
    coordinates = {}
    for first, z in RINGS:
        center = np.array([0., z])
        geometry = np.array([verts(parts[i]) for i in range(first, first + 36)])
        radial = geometry[:, :, [0, 2]] - center
        radii = np.linalg.norm(radial, axis=2)
        outer_radius = np.median(radii[radii > 6.2])
        inner = radii < 6.2
        assert abs(outer_radius - 6.4005) < 1e-5 and np.max(abs(radii[inner] - 6.0505)) < 1e-5
        for row, iid in enumerate(range(first, first + 36)):
            part = parts[iid]
            assert part.get("id") == "701" and color(part) != "E2FFFF"
            assert all(float(part.find("rotation").get(a)) == 0 for a in "xyz")
            assert all(float(part.find("scale").get(a)) == 1 for a in "xyz")
            angles = np.rint(np.degrees(np.arctan2(radial[row, :, 0], radial[row, :, 1])) / 10.) * 10.
            angles = np.radians(angles[inner[row]])
            circle = center + (outer_radius - THICKNESS) * np.c_[np.sin(angles), np.cos(angles)]
            pivot = [float(part.find("position").get(a)) for a in "xz"]
            coordinates[iid] = {
                prefix + axis: format(value, ".9f")
                for j, point in zip(np.flatnonzero(inner[row]), circle - pivot, strict=True)
                for prefix in [ng.PRE[j]]
                for axis, value in zip("xz", point)
            }

    def replace(match):
        block = match[0]
        iid = int(ID.search(block)[1])
        if iid not in coordinates:
            return block
        new = coordinates[iid]
        def update(vertex):
            return re.sub(rb'(\w+)="([^"]*)"', lambda attr: attr[1] + b'="' +
                          new.get(attr[1].decode(), attr[2].decode()).encode() + b'"', vertex[0])
        return VERTEX.sub(update, block, count=1)

    return BLOCK.sub(replace, raw), set(coordinates)


def verify(raw, final, changed, original_raw):
    groups = lambda data: BLOCK.sub(b"", data)
    assert groups(raw) == groups(final)
    blocks = lambda data: {int(ID.search(m[0])[1]):m[0] for m in BLOCK.finditer(data)}
    before_blocks, after_blocks = blocks(raw), blocks(final)
    assert before_blocks.keys() == after_blocks.keys()
    assert {iid for iid in before_blocks if before_blocks[iid] != after_blocks[iid]} == changed
    assert all(VERTEX.sub(b"", before_blocks[i]) == VERTEX.sub(b"", after_blocks[i]) for i in changed)

    _, original = read(original_raw)
    _, before = read(raw)
    _, after = read(final)
    original_blocks = blocks(original_raw)
    assert all(after_blocks[i] == original_blocks[i] for i, p in original.items() if color(p) == "E2FFFF")
    all_forward = 0
    for iid, part in after.items():
        if part.get("id") != "701":
            continue
        v, f = ng.mesh(part)
        if check_forward(iid, v, f):
            assert iid not in changed
        all_forward += 1

    rings = []
    for first, z in RINGS:
        ids = range(first, first + 36)
        old = np.array([verts(before[i]) for i in ids])
        new = np.array([verts(after[i]) for i in ids])
        center = [0, z]
        position = lambda v: np.linalg.norm(v[:, :, [0, 2]] - center, axis=2)
        old_r, new_r = position(old), position(new)
        outer = old_r > 6.2
        assert np.array_equal(old[outer], new[outer])
        assert np.array_equal(old[:, :, 1], new[:, :, 1])
        t_before = old_r[outer].mean() - old_r[~outer].mean()
        thickness = new_r[outer].mean() - new_r[~outer]
        assert np.max(abs(thickness - THICKNESS)) < .00001

        max_gap = 0.
        for a, b in zip(new, np.roll(new, -1, axis=0)):
            d = np.linalg.norm(a[:, None] - b, axis=2)
            nearest = d.min(axis=1)
            assert (nearest < .001).sum() == 4
            max_gap = max(max_gap, np.partition(nearest, 3)[3])
        rings.append({
            "first_id": first, "center_z_m": z, "segments": len(ids),
            "before_radial_thickness_m": t_before,
            "after_radial_thickness_range_m": [float(thickness.min()), float(thickness.max())],
            "after_flat_face_thickness_m": float(thickness.mean()) * np.cos(np.radians(5)),
            "outer_diameter_m": 2 * float(new_r[outer].mean()),
            "inner_diameter_m": 2 * float(new_r[~outer].mean()),
            "max_3d_join_mm": 1000 * max_gap,
        })
    return {
        "input_sha256": hash_bytes(raw), "final_sha256": hash_bytes(final),
        "parts": len(after), "forward_positive_701": all_forward,
        "changed_701_ids": sorted(changed), "rings": rings,
    }


def main():
    raw = OUTPUT.read_bytes()
    hull_checks = json.loads((HERE / "verification.json").read_text("utf-8"))
    assert hash_bytes(raw) == hull_checks["sha256"]
    _, parts = read(raw)
    final, changed = modify(raw, parts)
    FINAL.write_bytes(final)
    original_raw = Path(hull_checks["input_file"]).read_bytes()
    assert hash_bytes(original_raw) == hull_checks["input_sha256"]
    report = verify(raw, FINAL.read_bytes(), changed, original_raw)
    (HERE / "barbettes.json").write_text(json.dumps(report, indent=2), "utf-8")
    print(json.dumps({k:v for k,v in report.items() if k != "changed_701_ids"}, indent=2))


if __name__ == "__main__":
    main()
