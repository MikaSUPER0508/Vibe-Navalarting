from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SKILL = Path.home() / ".codex/skills/navalart-native-shipwright/scripts"
sys.path[:0] = [str(SKILL), str(PROJECT / "work/schlieffen_v4"), str(PROJECT / "work/schlieffen_v6")]

import native_geometry as ng
from sections import components, cut, crossings
from survey import read_obj

GAME = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
BASE = GAME / "施里芬_船体阶段1_V8_整合.na"
ARCHIVE = Path("E:/施里芬.zip")
BLEND = Path("E:/slf无标题.blend")
REFERENCES = (Path.home() / "Downloads/Schlachtschiff H.na", GAME / "KMS Württemberg.na")
INPUT = HERE / "V8_Input.na"
OBJ = HERE / "Source.obj"
SCALE = 15
HULL, WATER, FLOOR, WOOD, RIM, HAWSE = ("实体船壳", "四层水线", "甲板底板", "甲板饰面", "齐平勾边", "锚窝与锚筒")
BODY = (HULL, WATER, FLOOR, WOOD, RIM, HAWSE)


def sha(path):
    return hashlib.file_digest(path.open("rb"), "sha256").hexdigest()


def snapshot():
    if not INPUT.exists():
        with INPUT.open("xb") as file:
            file.write(BASE.read_bytes())
    if not OBJ.exists():
        with ZipFile(ARCHIVE) as archive, OBJ.open("xb") as file:
            file.write(archive.read("施里芬.obj"))


def load(path):
    root = ET.parse(path).getroot()
    ship = root.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    groups = {g.get("name"): [int(i) for i in g.get("ids", "").split(",") if i]
              for g in ship.findall("partGroups/group")}
    meshes = {i: ng.mesh(p) for i, p in parts.items()}
    return root, parts, groups, meshes


def bounds(points):
    return np.round([points.min(0), points.max(0)], 5).tolist()


def source():
    cache = HERE / "source_hull.npz"
    if not cache.exists():
        vertices, objects = read_obj(OBJ, scale=SCALE)
        short = "gsb038_schlieffen_1944_"
        data = {}
        for (obj, _), faces in objects.items():
            key = obj.removeprefix(short)
            if key in ("bow_1_0", "bow_1_1", "stern_25_0", "stern_25_1", "midfront_255_0", "midback_60_0"):
                for k, m in enumerate(components(vertices[faces])):
                    if len(m) >= 8:
                        data[f"{key}.{k}"] = m
        np.savez_compressed(cache, **data)
    return dict(np.load(cache))


def geometry_summary(parts, groups, mesh):
    rows = {}
    for label, ids in groups.items():
        sub = [i for i in ids if mesh[i] is not None]
        if not sub:
            continue
        rows[label] = dict(count=len(ids), bounds=bounds(np.concatenate([mesh[i][0] for i in sub])),
                           material=Counter((p.find("color").get("hex"), p.find("armor").get("value"))
                                            for p in (parts[i] for i in sub)).most_common(),
                           middle=sum(np.max(np.abs(mesh[i][0][:, 2])) < 101 for i in sub),
                           front=sum(mesh[i][0][:, 2].mean() >= 101 for i in sub),
                           rear=sum(mesh[i][0][:, 2].mean() <= -101 for i in sub))
    return rows


def describe_parts(parts, ids, mesh):
    rows = []
    for i in sorted(ids):
        p = parts[i]
        vertices = mesh[i][0]
        rows.append([i, p.get("id"), p.find("color").attrib, p.find("armor").get("value"),
                     p.get("ignorePhysics"), bounds(vertices), np.round(vertices, 5).tolist()])
    return rows


def main():
    snapshot()
    _, parts, groups, mesh = load(INPUT)
    sources = source()
    inputs = {"baseline": {"file": str(BASE), "sha256": sha(INPUT)},
              "obj": {"archive": str(ARCHIVE), "archive_sha256": sha(ARCHIVE), "sha256": sha(OBJ),
                      "scale": SCALE, "forward": "+Z", "up": "+Y"},
              "blend": {"file": str(BLEND), "sha256": sha(BLEND)},
              "references": []}
    print("Baseline", len(parts), geometry_summary(parts, groups, mesh))
    for k, t in sources.items():
        if k.startswith(("bow", "stern")) and (len(t) >= 32 or k.endswith(".0")):
            print("Source", k, len(t), bounds(t.reshape(-1, 3)))
    for file in REFERENCES:
        _, p, g, m = load(file)
        v = np.concatenate([m[i][0] for i, elem in p.items() if m[i] is not None])
        candidates = [i for i, elem in p.items() if elem.get("id") == "701"
                      and abs(m[i][0][:, 2].mean()) > 0.65 * np.max(abs(v[:, 2]))
                      and np.ptp(m[i][0][:, 2]) > 3 and m[i][0][:, 1].mean() < 7]
        samples = sorted(candidates, key=lambda i: -np.ptp(m[i][0][:, 2]))[:10]
        samples += [i for i in (5589, 4608, 4891, 4892) if file == REFERENCES[1] and m.get(i) is not None]
        print(file.name, len(p), bounds(v), "selected examples", [(i, bounds(m[i][0])) for i in samples])
        inputs["references"].append({"file": str(file), "sha256": sha(file), "count": len(p),
                                     "bounds": bounds(v), "examples": describe_parts(p, samples, m)})
    data = {}
    for name, ids in groups.items():
        if name not in BODY:
            continue
        data[name] = describe_parts(parts, ids, mesh)
        bad = [i for i in ids if parts[i].get("id") == "701"
               and mesh[i][0][:4, 2].mean() <= mesh[i][0][4:, 2].mean()]
        print("Orientation", name, len(bad), bad[:12])
    (HERE / "inputs.json").write_text(json.dumps(inputs, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "baseline_vertices.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
