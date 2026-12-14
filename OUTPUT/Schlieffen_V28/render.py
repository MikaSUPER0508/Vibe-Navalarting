"""Same-scale OBJ, V27 and V28 visual reviews of the affected areas."""
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from geometry import HERE, PROJECT, OBJ, color, document, load_source, part_triangles
from study import FORWARD, AFT, BOW, STERN, FORWARD_WOOD, AFT_WOOD
sys.path.append(str(PROJECT/"work/schlieffen_v4"))
from delivery import raster


def rgb(value):
    return [int(value[i:i+2],16) for i in (0,2,4)]


def source_scene():
    t, c = [], []
    for (obj, mat), faces in load_source(OBJ).items():
        if not obj.startswith("gsb038") and not obj.startswith(("gm856","cm051","cm029")):
            continue
        clr = [106,126,135]
        if mat in (FORWARD_WOOD,AFT_WOOD):
            clr = [127,111,92]
        t.append(faces)
        c.append(np.tile(clr, (len(faces),1)))
    return np.concatenate(t), np.concatenate(c)


def ship_scene(path):
    _, _, parts, _ = document(path)
    geo = part_triangles(parts)
    return (np.concatenate(list(geo.values())),
            np.concatenate([np.tile(rgb(color(parts[i])),(len(t),1)) for i,t in geo.items()]))


PANELS = [
    ("舰艏折线与蓝标中前段 · 右舷", (12,5.15,68), (1,.19,.20), 7.0, (34,110,2,8.12)),
    ("舰艏折线 · 左舷", (-9,5.65,91.0), (-1,.19,.05), 22, (80,103,2.8,8.0)),
    ("图1 · 两层舷侧走道", (5.6,11.75,29.18), (1,.085,.06), 42, (22.0,35.5,8.8,15.5)),
    ("图2 · 主塔楼后缘围板", (1.4,28.76,20.21), (1,.26,-.63), 65, (19.1,24.6,26.9,30.0)),
    ("图3 · 主舰桥上甲板", (0,23.0,25.9), (1,1.6,-.38), 28, (20,33.0,21.5,24.0)),
    ("主舰桥上部俯视", (0,27.9,24.4), (0,1,.12), 27, (19.0,33.0,27.4,30.5)),
    ("图4 · 上层建筑楼梯落脚", (4.9,13.5,26.7), (1,.42,-.14), 51, (23,31.2,9.6,15.9)),
    ("前烟囱平台与栏杆", (0,18.8,12.6), (1,.53,-.36), 23, (3.7,19.9,16.8,21.0)),
    ("后烟囱平台与栏杆", (0,18.8,-12.5), (-1,.62,.32), 18, (-22.0,-3.2,16.7,21.5)),
    ("前主炮空心座", (0,9.1,60.2), (1,1.25,.6), 14.0, (45,87,7.2,13)),
    ("后主炮空心座", (0,7.1,-64.0), (-1,1.1,.57), 10.0, (-95,-38,5.1,10)),
]


def panel(image, scenes, entries, title):
    width, height = 440, 226
    font = "C:/Windows/Fonts/msyh.ttc"
    small = ImageFont.truetype(font, 16)
    large = ImageFont.truetype(font, 22)
    im = Image.new("RGB", (12+len(scenes)*(width+12),66+len(entries)*(height+30)), "#152230")
    d = ImageDraw.Draw(im)
    d.text((12,8),title,fill="#f4f6f7",font=large)
    for i,(label,_,_) in enumerate(scenes):
        d.text((12+i*(width+12),41),label,fill="#9dd3dc",font=small)
    for j,(name,center,view,scale,clip) in enumerate(entries):
        yy = 65+j*(height+30)
        d.text((12,yy),name,fill="white",font=small)
        za,zb,ya,yb = clip
        for i,(_,s,c) in enumerate(scenes):
            keep = ((s[:,:,2].max(1)>=za)&(s[:,:,2].min(1)<=zb)&
                    (s[:,:,1].max(1)>=ya)&(s[:,:,1].min(1)<=yb))
            im.paste(raster(s[keep],c[keep],np.array(center),view,[0,0,-1],
                            (width,height),scale),(12+i*(width+12),yy+23))
    im.save(image)


def main():
    inputs = [("施里芬 OBJ ×15", *source_scene()),("实档 V27", *ship_scene(HERE/"input.na"))]
    if len(sys.argv) == 1:
        panel(HERE/"V27_survey.png",inputs,PANELS[:9],"Schlieffen V27 返工定位")
    else:
        inputs.append(("Schlieffen V28",*ship_scene(Path(sys.argv[1]))))
        panel(HERE/"船体与炮座.png",inputs,[PANELS[i] for i in (0,1,9,10)],"施里芬 V28 · 船体与炮座")
        panel(HERE/"上层建筑.png",inputs,PANELS[2:9],"施里芬 V28 · 上层建筑")


if __name__ == "__main__":
    main()
