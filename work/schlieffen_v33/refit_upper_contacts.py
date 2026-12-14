import csv
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import STAGE, ng

UPPER = {270043, 270045, 270047}


def read_samples():
    samples = {}
    with (STAGE / "resampled_contacts.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            iid, side = int(row["part"]), int(row["side"])
            if iid in UPPER:
                point = [float(row[axis + "_m"]) for axis in "xyz"]
                samples.setdefault((iid, side), []).append(point)
    return {key: np.asarray(value) for key, value in samples.items()}


def share_contact_points(part, samples):
    iid = int(part.get("instanceId"))
    vertices, _ = ng.mesh(part)
    node = part.find("vertexData")
    position_x = float(part.find("position").get("x"))
    assert all(float(part.find("rotation").get(axis)) == 0 for axis in "xyz")
    assert all(float(part.find("scale").get(axis)) == 1 for axis in "xyz")
    for key, (x, y, z) in zip(ng.PRE, vertices):
        if abs(y - 5.5) > 1e-9:
            continue
        profile = samples[iid, 1 if x > 0 else -1]
        corner = profile[np.argmin(abs(profile[:, 2] - z))]
        assert np.allclose(corner[1:], (y, z), atol=1e-9, rtol=0)
        node.set(key + "x", ng.fmt(corner[0] - position_x, decimals=9))


def main():
    samples = read_samples()
    tree = ET.parse(STAGE / "input_v31.na")
    parts = {int(p.get("instanceId")): p for p in tree.findall("./ship/part")}
    for iid in UPPER:
        share_contact_points(parts[iid], samples)
    output = STAGE / "upper_contact_working.na"
    tree.write(output, encoding="utf-8")

    before = {int(p.get("instanceId")): p for p in ET.parse(STAGE / "input_v31.na").findall("./ship/part")}
    after = {int(p.get("instanceId")): p for p in ET.parse(output).findall("./ship/part")}
    assert before.keys() == after.keys()
    changed = {iid for iid in before if ET.tostring(before[iid]) != ET.tostring(after[iid])}
    assert changed == UPPER
    for iid in sorted(UPPER):
        old, _ = ng.mesh(before[iid])
        current, faces = ng.mesh(after[iid])
        contact = np.isclose(old[:, 1], 5.5)
        assert np.array_equal(current[~contact], old[~contact])
        assert ng.volume(current, faces) > 0
        assert current[:4, 2].mean() > current[4:, 2].mean()
        assert np.max(np.abs(current[::2, 0] + current[1::2, 0])) <= 0.001
        for side in (1, -1):
            edge = current[contact & (current[:, 0] * side > 0)]
            edge = edge[np.argsort(edge[:, 2])]
            profile = samples[iid, side]
            fit = np.interp(profile[:, 2], edge[:, 2], edge[:, 0])
            error_mm = 1000 * np.max(np.abs(profile[:, 0] - fit))
            assert error_mm <= 0.5
            print(f"#{iid} side={side:+d}: source profile to corrected contact edge {error_mm:.6f} mm")


if __name__ == "__main__":
    main()
