import csv
import xml.etree.ElementTree as ET

import numpy as np

from check_inputs import GROUPS, STAGE, load_reference, ray_x, seam_edges


def sample_edge(triangles, edge, sign):
    axis = int(np.argmax(np.abs(edge[1, 1:] - edge[0, 1:]))) + 1
    count = int(np.ceil(abs(edge[1, axis] - edge[0, axis]) / 0.002))
    points = np.linspace(edge[0], edge[1], count + 1)
    keep = ((triangles[:, :, 1:].min(axis=1) <= edge[:, 1:].max(axis=0) + 1e-9).all(axis=1)
            & (triangles[:, :, 1:].max(axis=1) >= edge[:, 1:].min(axis=0) - 1e-9).all(axis=1))
    local = triangles[keep]
    target = []
    for _, y, z in points:
        hits = ray_x(local, y, z)
        target.append(sign * max(sign * hits[sign * hits > 0]))
    points[:, 0] = target
    return points


def main():
    ship = ET.parse(STAGE / "input_v31.na").getroot().find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    reference = load_reference()[GROUPS[0]]
    output = STAGE / "resampled_contacts.csv"
    with output.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["part", "side", "x_m", "y_m", "z_m", "offset_from_v31_mm",
                         "offset_from_resampled_endpoint_chord_mm"])
        for iid, side, edge in seam_edges(parts):
            profile = sample_edge(reference, edge, side)
            n = len(profile)
            old_chord = np.linspace(edge[0, 0], edge[1, 0], n)
            new_chord = np.linspace(profile[0, 0], profile[-1, 0], n)
            old_offset = (profile[:, 0] - old_chord) * 1000
            chord_offset = (profile[:, 0] - new_chord) * 1000
            writer.writerows([iid, side, *[f"{x:.9f}" for x in pt], f"{o:.6f}", f"{c:.6f}"]
                             for pt, o, c in zip(profile, old_offset, chord_offset))
            worst = int(np.argmax(np.abs(chord_offset)))
            print(f"{iid} side {side:+d} points {n}; corrected corner X={profile[0, 0]:.9f},"
                  f"{profile[-1, 0]:.9f}; remaining chord error {abs(chord_offset[worst]):.6f} mm"
                  f" at Y={profile[worst, 1]:.6f} Z={profile[worst, 2]:.6f}")


if __name__ == "__main__":
    main()
