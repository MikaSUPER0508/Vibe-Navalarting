"""Compare local OBJ, V25 input and the merged NavalArt V26 mesh."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent/"Schlieffen_V24_Repairs"
WORK = HERE.parents[1]/"work"
sys.path[:0] = [str(PRIOR), str(WORK/"schlieffen_v4"), str(WORK/"schlieffen_v24")]
from source import load_source
from delivery import raster
from native_geometry import mesh, rotation

PANELS = (
    ("1 右舷外板", [0,4.5,91], [1,.17,.03], 15, (73,108,-1,11)),
    ("1 左舷外板", [0,4.5,91], [-1,.17,.03], 15, (73,108,-1,11)),
    ("2 艏部导缆", [0,9.6,141.8], [1,.65,.86], 108, (136,145,6,12)),
    ("3 左舷半圆平台", [-5.5,10.4,31], [-1,.70,.36], 40, (26,36,8,12.7)),
    ("3 前固定平台与两舷廊桥", [0,15.35,35.7], [-.45,.91,.20], 33, (28,44,13.4,17)),
    ("4 塔楼圆座、主塔与右翼台", [0,23.7,28], [1,.27,.45], 16, (19,42,16,35)),
    ("4 塔楼圆座、主塔与左翼台", [0,23.7,28], [-1,.27,.45], 16, (19,42,16,35)),
    ("5 一号烟囱帽", [0,24.2,12.2], [1,.56,.23], 36, (6,18,20,28)),
    ("5 二号烟囱帽", [0,24.2,-9.83], [-1,.56,-.23], 36, (-17,-3,20,28)),
    ("6 后上构挡板", [0,13,-16.4], [-.68,.85,-.34], 23, (-28,-6,7,18)),
    ("6 后段通风与两舷圆形翼台", [0,7.5,-68.5], [1,.77,.18], 23, (-82,-54,4,15)),
)

def load_scene(path):
    parts = ET.parse(path).findall("ship/part")
    types = {p.get("id") for p in parts}
    stock = {}
    previous = WORK/"schlieffen_v24"
    legacy = WORK/"工作07_5000"/"funnels"
    caches = [*HERE.glob("*/stock.npz"), previous/"upper/stock.npz",
              previous/"funnels/stock.npz", previous/"crane/stock.npz",
              WORK/"schlieffen_v17_upper/stock.npz", legacy/"stock.npz"]
    for file in caches:
        with np.load(file) as archive:
            for code in types.intersection(archive.files) - stock.keys():
                stock[code] = archive[code]
    for file in legacy.glob("stock*.npy"):
        code = file.stem[5:]
        if code in types and code not in stock:
            stock[code] = np.load(file)
    triangles, colors = [], []
    missing = Counter()
    for part in parts:
        geometry = mesh(part)
        code = part.get("id")
        if geometry is not None:
            v,f = geometry
            shape = v[f]
        elif code in stock:
            xyz = {tag:np.array([float(part.find(tag).get(k)) for k in "xyz"])
                   for tag in ("scale","position")}
            shape = (stock[code]*xyz["scale"]) @ rotation(part.find("rotation")).T + xyz["position"]
        else:
            missing[code] += 1
            continue
        color = part.find("color").get("hex")
        triangles.append(shape)
        colors.append(np.tile([int(color[k:k+2],16) for k in (0,2,4)],(len(shape),1)))
    if missing:
        raise ValueError(("actual rendering mesh unavailable", missing))
    return np.concatenate(triangles), np.concatenate(colors), len(parts)


def render(candidate, dest):
    baseline = HERE/"input.na"
    final = candidate is not None
    source_parts = load_source(PRIOR/"reference.obj")
    source = np.concatenate(list(source_parts.values()))
    source_colors = np.tile([142,151,157], (len(source), 1))
    scenes = [(source, source_colors)]
    for model in ([baseline, candidate] if final else [baseline]):
        triangles, color, count = load_scene(model)
        scenes.append((triangles, color))
    w,h = 520,244
    image = Image.new("RGB", ((w+15)*len(scenes)+20, 73+len(PANELS)*(h+38)), "#101e2a")
    d = ImageDraw.Draw(image)
    path = "C:/Windows/Fonts/msyh.ttc"
    title = ImageFont.truetype(path, 23)
    font = ImageFont.truetype(path, 17)
    d.text((15,8), "施里芬局部回读和 OBJ 对照", fill="white", font=title)
    names = ["原始 OBJ ×15", "V25 复核底稿", "V26 返工成品"]
    for k in range(len(scenes)):
        d.text((15+k*(w+15),43), names[k], fill="#bde0df", font=font)
    for j,(name,center,view,scale,clip) in enumerate(PANELS):
        y = 77+j*(h+38)
        d.text((15,y), name, fill="white", font=font)
        zmin,zmax,ymin,ymax = clip
        for k,(triangles,colors) in enumerate(scenes):
            keep = (triangles[:,:,2].max(1)>=zmin) & (triangles[:,:,2].min(1)<=zmax)
            keep &= (triangles[:,:,1].max(1)>=ymin) & (triangles[:,:,1].min(1)<=ymax)
            tile = raster(triangles[keep], colors[keep], np.array(center), view, [0,0,-1], (w,h),scale)
            image.paste(tile,(15+k*(w+15),y+25))
    image.save(dest)
    manifest = {
        "input_sha256":sha256(baseline.read_bytes()).hexdigest(),
        "candidate_sha256":sha256(candidate.read_bytes()).hexdigest() if final else None,
        "image_sha256":sha256(dest.read_bytes()).hexdigest(),
        "source":"reference.obj", "source_triangles":len(source),
        "native_parts_rendered":count, "views":[row[0] for row in PANELS],
        "runtime_test":False,
    }
    dest.with_suffix(".json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), "utf-8")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--candidate",type=Path)
    args=parser.parse_args()
    render(args.candidate,args.output)

