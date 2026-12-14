"""Read the three supplied NavalArt hulls and the Hawaii OBJ at 15x."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import sys
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = Path(__file__).resolve().parent
SKILL = Path.home() / ".codex/skills/navalart-native-shipwright/scripts"
sys.path.insert(0, str(SKILL))
from native_geometry import mesh, volume

SAVES = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
ARCHIVE = Path.home() / "Downloads/夏威夷.zip"
FILES = (
    "IJN Heavy cruiser hull 日本重巡洋舰船体.na",
    "HMS Heavy cruiser hull.na",
    "USS Large cruiser hull.na",
)
SCALE = 15


def read_save(path):
    raw = path.read_bytes()
    root = ET.fromstring(raw)
    parts = root.findall("ship/part")
    return parts, [(p, *m) for p in parts if (m := mesh(p)) is not None], sha256(raw).hexdigest()


def read_obj():
    archive_hash = sha256(ARCHIVE.read_bytes()).hexdigest()
    with ZipFile(ARCHIVE, metadata_encoding="gbk") as archive:
        name, = [name for name in archive.namelist() if name.lower().endswith(".obj")]
        raw = archive.read(name)
    points, faces = [], defaultdict(list)
    obj, group, material = "", "", ""
    for line in raw.splitlines():
        tag, _, value = line.partition(b" ")
        if tag == b"v":
            points.append(tuple(map(float, value.split())))
        elif tag == b"o":
            obj = value.decode()
        elif tag == b"g":
            group = value.decode()
        elif tag == b"usemtl":
            material = value.decode()
        elif tag == b"f":
            ids = [int(item.split(b"/", 1)[0]) for item in value.split()]
            ids = [i - 1 if i > 0 else len(points) + i for i in ids]
            faces[obj, group, material].extend((ids[0], a, b) for a, b in zip(ids[1:], ids[2:]))
    meta = {"archive": str(ARCHIVE), "sha256": archive_hash, "obj": name,
            "obj_sha256": sha256(raw).hexdigest(), "scale": SCALE}
    return np.asarray(points) * SCALE, {k: np.asarray(v) for k, v in faces.items()}, meta


def components(points, faces):
    # Join duplicated UV seam vertices to identify edge-connected shells.
    _, indices = np.unique(faces, return_inverse=True)
    vertices, welded = np.unique(points[np.unique(faces)], axis=0, return_inverse=True)
    triangles = welded[indices].reshape(-1, 3)
    edges = np.sort(triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    _, shares = np.unique(edges, axis=0, return_inverse=True)
    order = np.argsort(shares, kind="stable")
    pairs = np.flatnonzero(np.diff(shares[order]) == 0)
    a, b = order[pairs] // 3, order[pairs + 1] // 3
    graph = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(faces), len(faces))).tocsr()
    _, labels = connected_components(graph, directed=False)
    return sorted((faces[labels == i] for i in np.unique(labels)), key=len, reverse=True)


def survey():
    for name in FILES:
        parts, geoms, digest = read_save(SAVES / name)
        print("\nSAVE", name, digest)
        print("PARTS", len(parts), Counter(p.get("id") for p in parts))
        print("GROUPS", len(ET.parse(SAVES / name).findall(".//partGroups/group")))
        print("IGNORE PHYSICS", Counter(p.get("id") for p in parts
                                       if p.get("ignorePhysics", "").lower() == "true"))
        for kind in ("0", "701"):
            entries = [(p, v, f) for p, v, f in geoms if p.get("id") == kind]
            if not entries:
                continue
            bounds = np.asarray([(v.min(0), v.max(0)) for p, v, _ in entries])
            print(kind, "bounds", bounds[:, 0].min(0).round(3), bounds[:, 1].max(0).round(3))
            print("colors", Counter(p.find("color").get("hex") for p, _, _ in entries).most_common(16))
            for c, _ in Counter(p.find("color").get("hex") for p, v, _ in entries).most_common(14):
                cc = [(p, v) for p, v, _ in entries if p.find("color").get("hex") == c]
                v = np.concatenate([v for _, v in cc])
                print(" ", c, len(cc), v.min(0).round(3), v.max(0).round(3),
                      "IDs", [p.get("instanceId") for p, _ in cc[:10]])
            if kind == "701":
                directions = Counter()
                near_zero_or_negative = 0
                for _, v, f in entries:
                    face = v[f[:2]]
                    mean_delta = v[:4, 2].mean() - v[4:, 2].mean()
                    normal_z = np.cross(face[:, 1] - face[:, 0], face[:, 2] - face[:, 0])[:, 2].sum()
                    sign = lambda n: "+" if n > 1e-9 else "-" if n < -1e-9 else "0"
                    directions[sign(mean_delta), sign(normal_z)] += 1
                    near_zero_or_negative += volume(v, f) <= 1e-9
                print("701 (mean Z difference, area-weighted native ABCD normal Z)", directions)
                print("Signed triangle volume <= 1e-9 m^3", near_zero_or_negative)
    points, groups, meta = read_obj()
    print("\nOBJ", meta)
    for key, f in groups.items():
        if any(s in key[0] for s in ("hawaii_1955", "rudder", "shaft", "propeller")):
            v = points[np.unique(f)]
            print(*key, len(f), v.min(0).round(3), v.max(0).round(3))


if __name__ == "__main__":
    survey()
