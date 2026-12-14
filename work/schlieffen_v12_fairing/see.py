import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from session import CANDIDATE,HERE,INPUT,read_full
from delivery import faces,raster
from inspect_inputs import source

FONT="C:/Windows/Fonts/msyh.ttc"


def compare(name, sets, views, dims=(492,291)):
    w,h=dims
    canvas=Image.new("RGB",(len(sets)*(w+12)+12, len(views)*(h+36)+49),"#111e2a")
    paint=ImageDraw.Draw(canvas)
    font=ImageFont.truetype(FONT,19)
    sub=ImageFont.truetype(FONT,14)
    for j,(label,f,c) in enumerate(sets):
        x=12+j*(w+12)
        paint.text((x,9),label,font=font,fill="#e9f1f8")
        for k,(caption,center,view,right,scale) in enumerate(views):
            y=47+k*(h+36)
            paint.text((x,y),caption,font=sub,fill="#c2d1dd")
            panel=raster(f,c,np.asarray(center),view,right,(w*2,h*2),scale*2.)
            canvas.paste(panel.resize((w,h),Image.Resampling.LANCZOS),(x,y+23))
    canvas.save(HERE/name)


def get(path):
    _,p,_,m=read_full(path)
    return faces(list(p),p,m)


def render():
    final=get(CANDIDATE)
    before=get(INPUT)
    data=source()
    t=np.concatenate([data[n] for n in ("bow_1_0.0","bow_1_1.0","stern_25_0.0","stern_25_0.1","stern_25_1.0")])
    ref=t,np.tile([111,119,124],(len(t),1))
    compare("V12_艏艉线型对照.png",[("原 OBJ ×15",*ref),("刚保存的 V11",*before),("V12 成品",*final)],[
        ("艉部竖向收束与水线",[0.,2.25,-135.1],[.51,.23,-.83],[1.,0.,0.],43.),
        ("艉缘上翘与末端圆收",[0.,4.88,-135.75],[.53,.45,-.74],[1.,0.,0.],79.),
        ("全宽实体圆艏",[0.,6.5,140.4],[.59,.52,.62],[1.,0.,0.],43.),
        ("右舷锚窝与内缘",[2.7,6.2,134.], [.89,.15,-.43],[0.,0.,-1.],73.),
        ("左舷锚窝与内缘",[-2.7,6.2,134.],[-.89,.15,-.43],[0.,0.,1.],73.)
    ])
    compare("V12_黄黑标与推进轴架.png",[("刚保存的 V11",*before),("V12 成品",*final)],[
        ("艏部黄标长段和勾边",[7.8,4.1,96.5],[.96,.22,.20],[0.,0.,-1.],23.),
        ("艉部黑标过渡段",[6.4,3.7,-113.0],[.88,.42,-.22],[0.,0.,1.],27.),
        ("外侧轴架根部",[6.42,-3.50,-107.3],[.69,-.57,-.45],[0.,0.,1.],59.),
        ("内侧轴架根部",[3.25,-4.20,-119.0],[.63,-.58,-.55],[0.,0.,1.],57.)
    ])


if __name__=="__main__":
    render()