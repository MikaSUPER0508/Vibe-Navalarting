import sys
from pathlib import Path

import numpy as np

here = Path(__file__).resolve().parent
scripts = Path.home() / ".codex/skills/navalart-native-shipwright/scripts"
sys.path.insert(0, str(scripts))
import native_geometry
import render_na

native_mesh = native_geometry.mesh
with np.load(here.parent / "schlieffen_v36/upper_stock.npz") as cache:
    stock = {name: cache[name] for name in cache.files}


with np.load(here.parent / "schlieffen_v39/open_stock.npz") as extra:
    stock.update({name: extra[name] for name in extra.files})

with np.load(here.parent / "schlieffen_v39/stock.npz") as extra:
    stock.update({name: extra[name] for name in ["1513","1514","1515"]})

with np.load(here.parent / "schlieffen_v39/other_stock.npz") as extra:
    stock.update({name: extra[name] for name in extra.files})

def mesh(part):
    kind = part.get("id")
    if kind not in stock:
        return native_mesh(part)
    local = stock[kind]
    scale = np.array([float(part.find("scale").get(axis)) for axis in "xyz"])
    position = np.array([float(part.find("position").get(axis)) for axis in "xyz"])
    v = (local.reshape(-1, 3) * scale) @ native_geometry.rotation(part.find("rotation")).T + position
    faces = np.arange(len(v)).reshape(-1, 3)
    return v, faces[:, [0, 2, 1]] if np.prod(scale) < 0 else faces


native_geometry.mesh = mesh
render_na.main()
