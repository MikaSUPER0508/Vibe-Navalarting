from pathlib import Path
import sys,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from model17 import HERE,FILE,INPUT,read_full,ng,rvec,STOCK_PATH,GRAY
from source17 import trilon
from delivery import raster
from verify import read_geometry


def set_mesh(path):
    _,p,g,m=read_full(path)
    q=np.load(STOCK_PATH)
    normals=[]
    pcol=[]
    for i,part in p.items():
        color=part.find("color").get("hex","707074")[:6]
        try:
            rgb=tuple(int(color[j:j+2],16) for j in (0,2,4))
        except ValueError:
            rgb=(100,111,116)
        code=part.get("id")
        if code in q:
            t=(q[code]*rvec(part,"scale"))@ng.rotation(part.find("rotation")).T+rvec(part,"position")
        elif m[i] is not None:
            v,f=m[i]
            t=v[f]
        else:
            continue
        normals.append(t)
        pcol.extend([rgb]*len(t))
    return np.concatenate(normals),np.array(pcol)


def chart(path,sets,views,w,h,col_names):
    im=Image.new("RGB",(w*len(sets)+12*(len(sets)+1),(h+34)*len(views)+55),"#13212d")
    d=ImageDraw.Draw(im)
    font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",18)
    small=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",15)
    for a,((m,c),title) in enumerate(zip(sets,col_names)):
        x=12+a*(w+12)
        d.text((x,12),title,font=font,fill="#e8ecef")
        for b,(name,center,view,right,scale) in enumerate(views):
            y=54+b*(h+34)
            d.text((x,y-21),name,font=small,fill="#b3c2cc")
            q=raster(m,c,np.asarray(center),view,right,(w,h),scale)
            im.paste(q,(x,y))
    im.save(HERE/path)


def preview():
    source=trilon()
    f=np.concatenate([v for k,v in source.items() if k.startswith(("gsb038","gg"))])
    old=set_mesh(INPUT)
    new=set_mesh(FILE)
    rgb=np.tile([110,122,131],(len(f),1))
    chart("V17_全舰与上层建筑.png",[(f,rgb),new],[
        ("全舰舷侧与舰炮",[0.,10.,1.],[.91,.19,.29],[0.,0.,-1.],2.76),
        ("舰桥和两座烟囱",[0.,16.2,5.],[.78,.40,.48],[0.,0.,-1.],8.8),
        ("大小平台与烟囱开口",[0.,17.0,8.],[.54,.77,.30],[0.,0.,-1.],8.2),
    ],720,360,["原 OBJ","V17 存档回读"])
    chart("V17_艏部装配与红标.png",[(f,rgb),new],[
        ("红标折线及与上方船体接边",[8.7,6.33,96.],[.97,.13,.20],[0.,0.,-1.],24.),
        ("艏部挡浪板和甲板",[0.,9.0,90.7],[.58,.61,.53],[0.,0.,-1.],35.),
        ("艏尖导缆结构",[0.,9.55,142.2],[-.92,.52,-.33],[0.,0.,1.],94.)
    ],520,300,["原 OBJ","V17 存档回读"])

if __name__=="__main__":
    preview()

