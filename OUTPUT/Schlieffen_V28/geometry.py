"""Common readback geometry for the NavalArt V28 refit."""
from collections import defaultdict
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PREVIOUS = PROJECT / "OUTPUT/Schlieffen_V27"
OBJ = PROJECT / "OUTPUT/Schlieffen_V26_Final/reference.obj"
SAVES = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(OBJ.parent),
    str(PROJECT / "outputs/NavalArt_Native_Toolkit_v1_1/Source"),
]
import native_geometry as ng
from source import load_source


def document(path):
    tree = ET.parse(path)
    ship = tree.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}
    groups = {g.get("hotkey"): g for g in ship.findall("partGroups/group")}
    return tree, ship, parts, groups


def vector(part, tag, default=0):
    element = part.find(tag)
    return np.array([float(element.get(a, default)) for a in "xyz"])


def color(part):
    return part.find("color").get("hex", "6B777B")


def stock_meshes():
    stock = {}
    for folder in ("work/schlieffen_v17_upper", "work/schlieffen_v24/upper", "work/schlieffen_v24/funnels",
                   "OUTPUT/Schlieffen_V26_Rework/05_funnels",
                   "work/alaska_cgn42_rails", "work/gw96_v8_stock"):
        for path in (PROJECT / folder).glob("*.npz"):
            with np.load(path) as archive:
                stock.update((k, archive[k]) for k in archive.files
                             if k.isdecimal() and archive[k].ndim == 3)
    supplemental=HERE/"stock_readback.npz"
    if supplemental.is_file():
        with np.load(supplemental) as archive:
            stock.update((k,archive[k]) for k in archive.files)
    return stock


def world_stock(part, local):
    return (local * vector(part, "scale", 1)) @ ng.rotation(part.find("rotation")).T + vector(part, "position")


def evaluated_shapes():
    shapes = {}
    with (PREVIOUS / "eval_1669_meshes.txt").open(encoding="utf-8") as stream:
        for header in stream:
            if not header.strip():
                continue
            ident, nv, nf, *tail = map(int, header.split()[1:])
            v = np.array([list(map(float, next(stream).split()[1:])) for _ in range(nv)])
            f = np.array([list(map(int, next(stream).split()[1:])) for _ in range(nf)])
            for _ in range(tail[0] if tail else 0):
                next(stream)
            shapes[ident] = v[f]
    return shapes


def part_triangles(parts):
    stock, shapes = stock_meshes(), evaluated_shapes()
    result = {}
    for ident, part in parts.items():
        kind = part.get("id")
        mesh = ng.mesh(part)
        if mesh is not None:
            v, f = mesh
            result[ident] = v[f]
        elif kind in stock:
            result[ident] = world_stock(part, stock[kind])
        elif kind == "1669" and ident in shapes:
            result[ident] = world_stock(part, shapes[ident])
    return result


def projected_union(triangles):
    polygons = []
    for tri in triangles[:, :, [0, 2]]:
        poly = Polygon(tri)
        if poly.area > 1e-8:
            polygons.append(poly)
    return unary_union(polygons)


def horizontal_faces(triangles, height, tolerance=.006):
    use = np.max(np.abs(triangles[:, :, 1] - height), axis=1) < tolerance
    return triangles[use]


def deck_polygons(triangles, height, tolerance=.006):
    return projected_union(horizontal_faces(triangles, height, tolerance))


def profile(triangles, axis, at):
    """Segments formed by intersecting source triangles with a station plane."""
    result = []
    for tri in triangles[(triangles[:, :, axis].min(1) < at) &
                         (triangles[:, :, axis].max(1) > at)]:
        intersections = []
        for a, b in zip(tri, np.roll(tri, -1, axis=0)):
            u, v = a[axis] - at, b[axis] - at
            if (u < 0) != (v < 0):
                intersections.append(a + (b-a) * (u/(u-v)))
        if len(intersections) == 2 and np.linalg.norm(intersections[1]-intersections[0]) > 1e-8:
            result.append(intersections)
    return np.array(result).reshape((-1, 2, 3))


def components(triangles):
    """Weld coordinate duplicates before finding connected source surfaces."""
    points, inv = np.unique(triangles.reshape((-1, 3)).round(6), axis=0, return_inverse=True)
    ids = inv.reshape((-1, 3))
    parent = list(range(len(points)))

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b, c in ids:
        root = find(a)
        parent[find(b)] = root
        parent[find(c)] = root
    rows = defaultdict(list)
    for i, a in enumerate(ids[:, 0]):
        rows[find(a)].append(i)
    return [triangles[rows[k]] for k in rows]
