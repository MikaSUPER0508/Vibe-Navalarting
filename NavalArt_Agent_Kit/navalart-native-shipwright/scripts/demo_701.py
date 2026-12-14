"""Build and read back a two-section NavalArt 701 seam in an offline example."""
import argparse
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from audit_na import load_model
from native_geometry import make_vertex_hull, mesh, volume


SNAP_TOLERANCE_M = 0.001
FORWARD = np.array([0.0, 0.0, 1.0])


def section(z, half_width):
    """Return port-bottom, starboard-bottom, port-top, starboard-top."""
    return np.array([
        [-half_width, -1.0, z], [half_width, -1.0, z],
        [-half_width, 0.0, z], [half_width, 0.0, z],
    ])


def loft(instance_id, front, rear):
    # Both end sections use the same point order. Native faces reverse the rear winding.
    vertices = np.vstack((front, rear))
    return make_vertex_hull(instance_id, vertices)


def inspect_piece(part):
    vertices, faces = mesh(part)
    triangles = vertices[faces[:2]]
    front_normal = np.cross(
        triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    ).sum(axis=0)
    forward_delta = (vertices[:4].mean(axis=0) - vertices[4:].mean(axis=0)) @ FORWARD
    signed_volume = volume(vertices, faces)
    if signed_volume <= 0 or forward_delta <= 0 or front_normal @ FORWARD <= 0:
        raise ValueError(f"Invalid volume or ABCD orientation for {part.get('instanceId')}")
    return vertices, float(forward_delta), signed_volume


def build_and_check(path):
    aft, shared, bow = section(0, 2), section(4, 1.5), section(7, 0.5)
    root = ET.Element("root")
    ship = ET.SubElement(root, "ship")
    ship.extend((loft(1, shared, aft), loft(2, bow, shared)))
    with path.open("xb") as output:
        ET.ElementTree(root).write(output, encoding="utf-8", xml_declaration=True)

    model = load_model(path)
    if not model.report["passed"] or model.report["type_counts"] != {"701": 2}:
        raise ValueError("Expected exactly two valid 701 parts in the saved XML")
    aft_mesh, aft_forward, aft_volume = inspect_piece(model.parts[1])
    bow_mesh, bow_forward, bow_volume = inspect_piece(model.parts[2])
    # ABCD on the aft part pairs with I–IV on the forward part.
    distances = np.linalg.norm(aft_mesh[:4] - bow_mesh[4:], axis=1)
    max_distance = float(distances.max())
    if max_distance > SNAP_TOLERANCE_M:
        raise ValueError(f"Shared-section seam exceeds {SNAP_TOLERANCE_M} meters")
    return {
        "sha256": model.report["sha256"],
        "parts": 2,
        "701_forward_count": 2,
        "abcd_forward_deltas_m": [aft_forward, bow_forward],
        "signed_volumes_m3": [aft_volume, bow_volume],
        "seam_pair_distances_m": distances.tolist(),
        "max_seam_distance_m": max_distance,
        "game_runtime_test": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to a new .na example file")
    args = parser.parse_args()
    print(json.dumps(build_and_check(args.output), indent=2))
