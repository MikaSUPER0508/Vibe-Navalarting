import json
import sys

import numpy as np
from PIL import Image, ImageDraw

from build_v21_hull import HERE, MARKED, PREVIOUS

sys.path.insert(0,str(PREVIOUS))
import render_comparison as render


def main():
    detail=json.loads((HERE/"construction.json").read_text(encoding="utf-8"))
    old=set(detail["replaced"])
    new={int(i) for i in detail["roles"]}
    ridge_pieces={int(i) for i,role in detail["roles"].items() if "斜棱" in role}
    render.HARD_TRACE=np.array(detail["ridge"])
    image=Image.new("RGB",(render.W,render.H),"#eff3f6")
    d=ImageDraw.Draw(image)
    text=render.text
    d.rectangle((0,0,render.W,136),fill="#1b2b3b")
    text(d,(48,21),"施里芬  按 V21 恢复两件斜棱",42,"#ffffff",True)
    text(d,(50,83),"艏部船体 · 右舷同镜位 · 存档回读",23,"#c3d2db")
    for base,title,n in ((170,"绿标底稿",len(old)),(607,"V21 排板",len(new))):
        d.rounded_rectangle((48,base,1672,base+400),radius=17,fill="#f8fafb",outline="#d6e0e6",width=2)
        text(d,(72,base+24),title,26,"#182b39",True)
        text(d,(1644,base+28),f"{n:,} 件",22,"#435c6e",True,"ra")
    render.overview(d,MARKED,old,404,False)
    render.overview(d,HERE/"candidate.na",new,841,True,"V21 原斜棱",ridge_pieces)
    text(d,(52,1027),"金线是 V21 原斜棱。蓝色两块为复用 V21 #41 和 #78 的整板。",20,"#435c6e")
    image.save(HERE/"V21_艏部排板对照.png")


if __name__=="__main__":
    main()
