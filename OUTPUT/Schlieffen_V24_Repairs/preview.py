"""Compare local OBJ, manual V24 input and the merged NavalArt model."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from source import load_source

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1]/"work"
sys.path[:0] = [str(WORK/"schlieffen_v4"), str(WORK/"schlieffen_v24")]
from delivery import raster
from delivery_preview import load_scene

PANELS = (
    ("1 右舷外板", [0,4.5,91], [1,.17,.03], 15, (73,108,-1,11)),
    ("1 左舷外板", [0,4.5,91], [-1,.17,.03], 15, (73,108,-1,11)),
    ("2 艏部导缆", [0,9.6,141.8], [1,.65,.86], 108, (136,145,6,12)),
    ("3 前部平台及廊桥", [0,15,32], [-.60,.93,.22], 19, (19,46,8,20)),
    ("3 前围板及承面", [0,13.7,35], [1,.45,.4], 21, (25,46,6,19)),
    ("4 塔楼与加强筋", [0,25.2,28], [-1,.24,.4], 24, (18,40,16,36)),
    ("5 一号烟囱帽", [0,24.2,12.2], [1,.56,.23], 36, (6,18,20,28)),
    ("5 二号烟囱帽", [0,24.2,-9.83], [-1,.56,-.23], 36, (-17,-3,20,28)),
    ("6 后上构挡板", [0,13,-16.4], [-.68,.85,-.34], 23, (-28,-6,7,18)),
    ("6 后段通风结构", [0,7.5,-68.5], [1,.71,.15], 20, (-83,-54,4,15)),
)


def render(candidate, dest):
    baseline = HERE/"input.na"
    final = candidate is not None
    source_parts = load_source()
    source = np.concatenate(list(source_parts.values()))
    source_colors = np.tile([142,151,157], (len(source), 1))
    scenes = [(source, source_colors)]
    for model in ([baseline, candidate] if final else [baseline]):
        triangles, color, _, count = load_scene(model)
        scenes.append((triangles, color))
    w,h = 520,244
    image = Image.new("RGB", ((w+15)*len(scenes)+20, 73+len(PANELS)*(h+38)), "#101e2a")
    d = ImageDraw.Draw(image)
    path = "C:/Windows/Fonts/msyh.ttc"
    title = ImageFont.truetype(path, 23)
    font = ImageFont.truetype(path, 17)
    d.text((15,8), "施里芬局部回读和 OBJ 对照", fill="white", font=title)
    names = ["OBJ", "用户 V24", "修订成品"]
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

