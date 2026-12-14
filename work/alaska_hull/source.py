from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import sys
import zipfile

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D / "deps"))
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

ARCHIVE = Path(os.environ.get("ALASKA_OBJ_ARCHIVE", Path.home() / "Downloads" / "阿拉斯加.zip"))
SCALE = 68.81


@dataclass
class Object:
    name: str
    material: str
    vertices: np.ndarray
    faces: np.ndarray
    uv: np.ndarray

    def components(self):
        # Weld only exact source coordinates. Exported UV seams duplicate vertices.
        points, nodes = np.unique(self.vertices, axis=0, return_inverse=True)
        triangles = nodes[self.faces]
        # Group by edges, so two shells touching at a point remain separate.
        edges = np.sort(triangles[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
        _, inv = np.unique(edges, axis=0, return_inverse=True)
        order = np.argsort(inv, kind="stable")
        pairs = np.flatnonzero(np.diff(inv[order]) == 0)
        a, b = order[pairs] // 3, order[pairs + 1] // 3
        graph = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(triangles), len(triangles))).tocsr()
        _, labels = connected_components(graph, directed=False)
        return sorted((np.flatnonzero(labels == i) for i in np.unique(labels)), key=len, reverse=True)


def read_source(archive=ARCHIVE):
    with zipfile.ZipFile(archive, metadata_encoding="gbk") as z:
        obj_name = next(i for i in z.namelist() if i.lower().endswith(".obj"))
        obj = z.read(obj_name)
    vertices, uvs, objects = [], [], {}
    for line in obj.decode("utf-8-sig").splitlines():
        fields = line.split()
        if not fields:
            continue
        tag, *args = fields
        if tag == "v":
            vertices.append(tuple(map(float, args)))
        elif tag == "vt":
            uvs.append(tuple(map(float, args[:2])))
        elif tag == "o":
            name = args[0]
            material, faces, texture = "", [], []
            objects[name] = [material, faces, texture]
        elif tag == "usemtl":
            objects[name][0] = args[0]
        elif tag == "f":
            indices = [tuple(int(i) - 1 for i in item.split("/")[:2]) for item in args]
            for i in range(1, len(indices) - 1):
                v, vt = zip(indices[0], indices[i], indices[i + 1])
                faces.append(v)
                texture.append(vt)
    points, uv_points = np.array(vertices) * SCALE, np.array(uvs)
    result = {}
    for name, (material, faces, texture) in objects.items():
        key = int(name.rsplit("_", 1)[-1])
        ids, inverse = np.unique(faces, return_inverse=True)
        result[key] = Object(name, material, points[ids], inverse.reshape(-1, 3), uv_points[texture])
    return result, dict(
        archive=str(archive), archive_sha256=sha256(archive.read_bytes()).hexdigest(),
        obj=obj_name, obj_sha256=sha256(obj).hexdigest(), scale=SCALE,
    )


if __name__ == "__main__":
    objs, metadata = read_source()
    print(metadata)
    for k, o in objs.items():
        print(k, o.name, len(o.vertices), len(o.faces), o.vertices.min(0).round(3), o.vertices.max(0).round(3))
        if k not in (0, 2, 3, 4, 5, 8, 9, 41, 42):
            continue
        for i, c in enumerate(o.components()[:55]):
            t = o.vertices[o.faces[c]].reshape(-1, 3)
            print("  ", i, len(c), t.min(0).round(3), t.max(0).round(3))
