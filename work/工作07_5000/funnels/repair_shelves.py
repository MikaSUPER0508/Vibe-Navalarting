from __future__ import annotations

import copy
import hashlib
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

sys_path = Path("C:/Users/11596/.codex/skills/navalart-native-shipwright/scripts")
import sys

sys.path.insert(0, str(sys_path))
import native_geometry as ng


HERE = Path(__file__).parent
SOURCE = HERE / "funnels_candidate.na"
OUTPUT = HERE / "final_supported.na"
MANIFEST_SOURCE = HERE / "geometry.json"
MANIFEST_OUTPUT = HERE / "geometry_final.json"
TOP_Y = 23.038
PAD_THICKNESS = 0.032
PAD_COLOR = "68747A"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def set_vector(element: ET.Element, values: dict[str, float]) -> None:
    element.attrib = {axis: ng.fmt(value) for axis, value in values.items()}


def main() -> None:
    manifest = json.loads(MANIFEST_SOURCE.read_text(encoding="utf-8"))
    if digest(SOURCE) != manifest["sha256"]:
        raise RuntimeError("The builder output does not match geometry.json")

    tree = ET.parse(SOURCE)
    ship = tree.find("ship")
    if ship is None:
        raise RuntimeError("The source file has no ship element")

    parts = {int(part.get("instanceId")): part for part in ship.findall("part")}
    if len(parts) != len(ship.findall("part")):
        raise RuntimeError("The source contains duplicate instance IDs")

    upper = next(
        group for group in ship.findall("./partGroups/group")
        if group.get("name") == "上层建筑"
    )
    group_ids = [int(value) for value in upper.get("ids", "").split(",") if value]
    next_id = max(parts) + 1
    support_ids: dict[str, int] = {}
    support_parts: list[ET.Element] = []

    for side in ("fore", "aft"):
        vents = [
            int(instance_id)
            for instance_id, role in manifest["types"].items()
            if role == f"{side} hollow vent"
        ]
        if len(vents) != (20 if side == "fore" else 14):
            raise RuntimeError(f"Expected all stock 1148 vents on the {side} funnel")

        for vent_id in vents:
            vent = parts[vent_id]
            support = copy.deepcopy(vent)
            support_id = next_id
            next_id += 1

            support.set("instanceId", str(support_id))
            support.set("id", "1148")
            support.attrib.pop("ignorePhysics", None)

            position = support.find("position")
            scale = support.find("scale")
            color = support.find("color")
            if position is None or scale is None or color is None:
                raise RuntimeError(f"Vent {vent_id} is missing transform or color data")

            set_vector(position, {
                "x": float(vent.find("position").get("x")),
                "y": TOP_Y - PAD_THICKNESS / 2,
                "z": float(vent.find("position").get("z")),
            })
            scale.set("y", ng.fmt(PAD_THICKNESS))
            color.set("hex", PAD_COLOR)
            color.set("gloss", "0")

            support_parts.append(support)
            support_ids[str(vent_id)] = support_id
            group_ids.append(support_id)
            manifest["added"].append(support_id)
            manifest["types"][str(support_id)] = f"{side} vent shelf"

    part_groups = ship.find("partGroups")
    insert_at = list(ship).index(part_groups) if part_groups is not None else len(ship)
    for offset, part in enumerate(support_parts):
        ship.insert(insert_at + offset, part)

    upper.set("ids", ",".join(map(str, group_ids)))
    ET.indent(tree, space="  ")
    OUTPUT.write_bytes(ET.tostring(tree.getroot(), encoding="utf-8") + b"\n")

    manifest["support_ids"] = support_ids
    manifest["candidate_sha256"] = digest(SOURCE)
    manifest["sha256"] = digest(OUTPUT)
    manifest["support_geometry"] = {
        "stock_id": 1148,
        "top_y": TOP_Y,
        "bottom_y": TOP_Y - PAD_THICKNESS,
        "thickness_m": PAD_THICKNESS,
        "physics_enabled": True,
    }
    MANIFEST_OUTPUT.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"output={OUTPUT}")
    print(f"supports_added={len(support_parts)}")
    print(f"total_parts={len(parts) + len(support_parts)}")
    print(f"sha256={manifest['sha256']}")


if __name__ == "__main__":
    main()
