from collections import Counter, defaultdict
import copy
import json
import xml.etree.ElementTree as ET

import numpy as np

from inspect_inputs import BODY, FLOOR, GAME, HAWSE, HERE, HULL, INPUT, PROJECT, RIM, WATER, WOOD, load, ng, sha
from rebuild import ORDERS

LIMIT = 3000
BOW_JOIN, STERN_JOIN = 114.0, -106.0
FINAL_NAME = "施里芬_船体阶段1_V10_艏艉曲线与锚洞.na"
OUTPUT = PROJECT / "outputs/Schlieffen_V10_Fair_Hull"
CANDIDATE = HERE / FINAL_NAME
SHELL = "6F7275"
BELOW = "6E5041"
STEEL = "636A6C"
TIMBER = "AA9575"
WATER_COLORS = [["6C5245", -1.04], ["69564B", -.52], ["655A54", 0.], ["625E5C", .52]]
REFLECT = np.array([-1., 1., 1.])


def normals(v):
    t = v[ng.F]
    return np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])


def unit(v):
    return np.asarray(v) / np.linalg.norm(v)


def order_cell(points):
    """Choose a cube symmetry with a sound native triangulation and forward ABCD."""
    variants = np.asarray(points).reshape(8, 3)[ORDERS]
    faces = variants[:, ng.F]
    n = np.cross(faces[:, :, 1] - faces[:, :, 0], faces[:, :, 2] - faces[:, :, 0])
    vol = np.einsum("ijk,ijk->ij", faces[:, :, 0] - variants.mean(1)[:, None, :], n).sum(1) / 6
    front = n[:, :2].sum(1)
    span = variants[:, :4, 2].mean(1) - variants[:, 4:, 2].mean(1)
    pair = n.reshape(-1, 6, 2, 3)
    bend = np.einsum("ijk,ijk->ij", pair[:, :, 0], pair[:, :, 1])
    valid = (span > 1.e-6) & (front[:, 2] > 1.e-8) & (vol > 1.e-8) & (bend.min(1) >= -1.e-9)
    valid &= np.linalg.norm(n, axis=2).min(1) > 1.e-9
    if not valid.any():
        raise ValueError(("folded or non-forward cell", np.asarray(points).round(5).tolist()))
    score = front[:, 2] / np.maximum(1.e-10, np.linalg.norm(front, axis=1))
    return variants[np.argmax(np.where(valid, score, -np.inf))]


def marker(p):
    return (tuple(sorted((k, v) for k, v in p.attrib.items() if k != "instanceId")),
            tuple(ET.tostring(c) for c in p if c.tag not in {"position", "rotation", "scale", "vertexData"}),
            p.find("vertexData").get("sym", "None"))


def cell_face_key(v):
    return tuple(sorted(map(tuple, np.round(v, 4))))


def planar_outer(v, tol):
    for face in v[ng.F].reshape(6, 6, 3):
        _, singular, _ = np.linalg.svd(face - face.mean(0))
        if singular[-1] > tol:
            return False
    return True


def unite_exact(a, b, first, shared, tolerance=.00045):
    """Join two consistently labeled neighboring cells along a complete face."""
    if np.linalg.norm(a[shared] - b[first], axis=1).max() > tolerance:
        return None
    new = a.copy()
    new[shared] = b[shared]
    v, u = new[first], new[shared] - new[first]
    denominator = np.einsum("ij,ij->i", u, u)
    if denominator.min() <= 1.e-10:
        return None
    t = np.einsum("ij,ij->i", a[shared] - v, u) / denominator
    error = np.linalg.norm(a[shared] - (v + t[:, None] * u), axis=1).max()
    if error > tolerance or t.min() < 0 or t.max() > 1 or not planar_outer(new, tolerance):
        return None
    if ng.volume(new, ng.F) <= 1.e-8:
        return None
    return new, float(error)


class Edit:
    def __init__(self):
        self.root, self.parts, self.groups, self.meshes = load(INPUT)
        self.ship = self.root.find("ship")
        self.group_xml = self.ship.find("partGroups")
        self.owners = defaultdict(list)
        for name, ids in self.groups.items():
            for i in ids:
                self.owners[i].append(name)
        self.new = {}
        self.modified = {}
        self.deleted = {}
        self.plan = {}
        self.intended = {}
        self.next_id = max(self.parts) + 1
        self.merges = []

    def end_selection(self):
        for name in BODY:
            for i in self.groups[name]:
                v = self.meshes[i][0]
                if name == HAWSE or v[:, 2].min() >= BOW_JOIN - .00012 or v[:, 2].max() <= STERN_JOIN + .00012:
                    self.deleted[i] = "艏部" if v[:, 2].mean() > 0 else "艉部"
                elif v[:, 2].max() > BOW_JOIN + .00012 or v[:, 2].min() < STERN_JOIN - .00012:
                    raise ValueError(("splice cuts a retained part", i, v[:, 2].min(), v[:, 2].max()))

    def merge_middle(self):
        keys = {}
        geometry = {}
        for i, p in self.parts.items():
            if i in self.deleted or p.get("id") != "701":
                continue
            if not self.owners[i] or not set(self.owners[i]) <= set(BODY[:-1]):
                continue
            v = self.meshes[i][0]
            if np.max(np.abs(v[:, 2])) > 103. or len(np.unique(np.round(v, 6), axis=0)) != 8:
                continue
            keys[i] = (tuple(self.owners[i]), marker(p))
            geometry[i] = v
        merged = {}
        for first, shared in (([0, 1, 2, 3], [4, 5, 6, 7]),
                              ([0, 1, 4, 5], [2, 3, 6, 7]),
                              ([0, 1, 2, 3], [4, 5, 6, 7])):
            while True:
                lookup = defaultdict(list)
                for i, v in geometry.items():
                    lookup[(keys[i], cell_face_key(v[first]))].append(i)
                used = set()
                for i in list(geometry):
                    if i in used or i not in geometry:
                        continue
                    a = geometry[i]
                    for j in lookup[(keys[i], cell_face_key(a[shared]))]:
                        if j == i or j in used or j not in geometry:
                            continue
                        result = unite_exact(a, geometry[j], first, shared)
                        if result is None:
                            continue
                        v, error = result
                        # Keep the original metadata from the survivor, including all group ownership.
                        geometry[i] = merged[i] = v
                        self.deleted[j] = "中段合板"
                        self.merges.append({"keep": i, "absorb": j, "groups": self.owners[i], "residual_m": error})
                        del geometry[j]
                        merged.pop(j, None)
                        used.update((i, j))
                        break
                if not used:
                    break
        for i, v in merged.items():
            self.modified[i] = self.replace_701(self.parts[i], v)

    def replace_701(self, original, v):
        part = copy.deepcopy(original)
        vertices = np.asarray(v).round(6)
        baked = ng.make_vertex_hull(original.get("instanceId"), vertices, decimals=6)
        self.intended[int(original.get("instanceId"))] = vertices.tolist()
        for tag in ("vertexData", "position", "rotation", "scale"):
            part.find(tag).attrib.update(baked.find(tag).attrib)
        return part

    def add(self, group, vertices, color, *, role, armor=0, wooden=False, physics=True):
        vertices = np.asarray(vertices).round(6)
        v = order_cell(vertices)
        part = ng.make_vertex_hull(self.next_id, v, color, armor=armor, physics=physics, decimals=6)
        if wooden:
            part.find("color").set("deckType", "Wooden")
        self.intended[self.next_id] = v.tolist()
        self.new[self.next_id] = (group, role, part)
        self.next_id += 1
        return self.next_id - 1

    def slab(self, group, a, b, color, *, role, armor=0, wooden=False, physics=True):
        """Closed quad-to-quad plate. Loops use the same corner correspondence."""
        a, b = np.asarray(a), np.asarray(b)
        return self.add(group, np.r_[a[[0, 1, 3, 2]], b[[0, 1, 3, 2]]],
                        color, role=role, armor=armor, wooden=wooden, physics=physics)

    def write(self):
        group_ids = {k: [i for i in ids if i not in self.deleted] for k, ids in self.groups.items()}
        for i, p in self.parts.items():
            if i in self.deleted:
                self.ship.remove(p)
            elif i in self.modified:
                idx = list(self.ship).index(p)
                self.ship.remove(p)
                self.ship.insert(idx, self.modified[i])
        cursor = list(self.ship).index(self.group_xml)
        for i, (name, role, p) in self.new.items():
            group_ids[name].append(i)
            self.ship.insert(cursor, p)
            cursor += 1
        for g in self.group_xml.findall("group"):
            ids = group_ids[g.get("name")]
            g.set("ids", ",".join(map(str, ids)))
            if g.get("primary") not in set(map(str, ids)):
                g.set("primary", str(ids[0]))
        count = len(self.ship.findall("part"))
        if count > LIMIT:
            raise ValueError(("part limit", count))
        self.ship.set("description", "施里芬 船体阶段1 V10 · 艏艉曲线、锚洞与中段减件")
        ET.indent(self.root, space="  ")
        ET.ElementTree(self.root).write(CANDIDATE, encoding="utf-8", xml_declaration=True)
        plan = {"baseline": sha(INPUT), "final": sha(CANDIDATE), "parts": count, "limit": LIMIT,
                "removed": self.deleted, "modified": list(self.modified), "merges": self.merges,
                "intended_vertices": self.intended,
                "new": {i: [g, r] for i, (g, r, e) in self.new.items()}, **self.plan}
        (HERE / "build.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Parts", count, "Removed", Counter(self.deleted.values()), "Added", Counter(r for _, r, _ in self.new.values()))
