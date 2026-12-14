import json
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

from survey_marks import HERE, INPUT, ng
from check_refit import HARD_TRACE
from render_work_preview import clip, normalize, text

W, H = 1720, 1080
LOOK = normalize(np.array([1.0, 0.14, 0.10]))
RIGHT = normalize(np.array([-LOOK[2], 0, LOOK[0]]))
UP = np.cross(RIGHT, LOOK)


def geometry(path):
    for part in ET.parse(path).findall("./ship/part"):
        if part.get("id") not in ("0","701"):
            continue
        z0 = float(part.find("position").get("z"))
        if not 20 <= z0 <= 118:
            continue
        vertices, faces = ng.mesh(part)
        if vertices[:,2].min()>111 or vertices[:,2].max()<29 or vertices[:,1].min()>10.5:
            continue
        color = bytes.fromhex(part.find("color").get("hex")[:6])
        yield int(part.get("instanceId")), vertices, faces, np.asarray(list(color),float)


def overview(draw, path, selected, base_y, real_trace, trace_label="OBJ 原斜棱", accent=()):
    light = normalize(np.array([0.95,0.60,0.35]))
    solids = []
    outline = []
    origin = np.array([8.2,5.30,70.1])
    factor = 18.55

    def project(vertex):
        d = np.asarray(vertex) - origin
        return float(856 + (d @ RIGHT)*factor), float(base_y - (d @ UP)*factor)

    for iid,vertices,faces,rgb in geometry(path):
        tag = iid in selected
        marked = list(rgb)==[255,0,0]
        green = list(rgb)==[0,255,0]
        palette = np.array([196,65,61]) if marked else (rgb*0.44 + np.array([143,167,185])*0.56)
        if tag:
            palette = np.array([103,145,161])
        if green:
            palette = np.array([91,153,91])
        if iid in accent:
            palette = np.array([68,143,168])
        for q in vertices[faces]:
            n = np.cross(q[1]-q[0],q[2]-q[0])
            if n @ LOOK <= 1e-9:
                continue
            region = q
            for d, a, k in ((2,29,1),(2,111,-1),(1,2.52,1),(1,10.5,-1)):
                region = clip(region,d,a,k)
                if not len(region):
                    break
            if not len(region):
                continue
            shade = 0.72 + 0.34*max(0,normalize(n)@light)
            solids.append((float(region.mean(axis=0)@LOOK),[project(v) for v in region],
                           tuple(np.minimum(255,palette*shade).astype(int))))
        if tag and min(vertices[[1,3,5,7],0])>0:
            q = vertices[[1,3,7,5,1]]
            if q[:,2].min() >=29 and q[:,2].max()<=111:
                outline.append([project(v) for v in q])
    for _,q,color in sorted(solids):
        draw.polygon(q,fill=color)
    for line in outline:
        draw.line(line,fill="#3c5966" if real_trace else "#536670",width=1,joint="curve")
    if real_trace:
        line=[project(p) for p in HARD_TRACE]
        draw.line(line,fill="#fff3d4",width=6,joint="curve")
        draw.line(line,fill="#da8526",width=3,joint="curve")
        for x,y in line[1:4]:
            draw.ellipse((x-3,y-3,x+3,y+3),fill="#da8526",outline="#ffffff",width=1)
        tip=line[2]
        draw.line([tip,(tip[0]+18,tip[1]-46),(tip[0]+139,tip[1]-46)],fill="#9f561c",width=2)
        text(draw,(tip[0]+28,tip[1]-73),trace_label,20,"#762e13",True)


def main():
    summary=json.loads((HERE/"candidate_summary.json").read_text(encoding="utf-8"))
    old_ids={int(i) for i in summary["targets"]}
    new_ids={int(i) for i in summary["new"]}
    i=Image.new("RGB",(W,H),"#eff3f6")
    d=ImageDraw.Draw(i)
    d.rectangle((0,0,W,136),fill="#1b2b3b")
    text(d,(48,21),"施里芬  艏部船体重新排板",42,"#ffffff",True)
    text(d,(50,83),"标记区 · 右舷同镜位 · 原位接红标",23,"#c3d2db")
    for base,title,n in ((170,"用户标记底稿",len(old_ids)),(607,"长板返工",len(new_ids))):
        d.rounded_rectangle((48,base,1672,base+400),radius=17,fill="#f8fafb",outline="#d6e0e6",width=2)
        text(d,(72,base+24),title,26,"#182b39",True)
        text(d,(1644,base+28),f"{n:,} 件",22,"#435c6e",True,"ra")
    overview(d,INPUT,old_ids,404,False)
    overview(d,HERE/"candidate.na",new_ids,841,True)
    text(d,(52,1027),"金色为 OBJ 原斜棱。红色是本轮保留的接合标记。",20,"#435c6e")
    i.save(HERE/"艏部排板对照.png")


if __name__=="__main__":
    main()
