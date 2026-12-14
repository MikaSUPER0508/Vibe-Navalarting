"""Read the named OBJ directly in the established ship coordinate system."""
from collections import defaultdict
from pathlib import Path
import json

import numpy as np

HERE = Path(__file__).resolve().parent
SCALE = 15.0


def load_source(path=HERE/"reference.obj", objects=None):
    vertices = []
    faces = defaultdict(list)
    name, material = "", ""
    with path.open("rb") as stream:
        for line in stream:
            if line.startswith(b"v "):
                vertices.append(tuple(map(float,line.split()[1:4])))
            elif line.startswith(b"o "):
                name = line[2:].strip().decode("utf-8")
            elif line.startswith(b"usemtl "):
                material = line[7:].strip().decode("utf-8")
            elif line.startswith(b"f ") and (objects is None or name in objects):
                seq = [int(value.split(b"/",1)[0]) for value in line.split()[1:]]
                inds = [i-1 if i > 0 else len(vertices)+i for i in seq]
                faces[name, material].extend((inds[0],b,c) for b,c in zip(inds[1:], inds[2:]))
    vertices = SCALE*np.array(vertices)
    return {key:vertices[indices] for key, indices in faces.items()}


if __name__ == "__main__":
    source = load_source()
    keys = list(source)
    rows = []
    for name in dict.fromkeys(name for name,_ in keys):
        selected = [source[k] for k in keys if k[0] == name]
        lower = np.min([f.min((0,1)) for f in selected],0)
        upper = np.max([f.max((0,1)) for f in selected],0)
        rows.append(dict(name=name, faces=sum(map(len, selected)),
                         min=lower.round(5).tolist(), max=upper.round(5).tolist(),
                         materials=[m for n,m in keys if n==name]))
    (HERE/"source_inventory.json").write_text(json.dumps(rows, indent=2), "utf-8")
    print(len(rows), "objects", sum(map(len,source.values())), "triangles")

