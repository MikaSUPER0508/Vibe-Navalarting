import json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from stage import *
from inspect_inputs import source
from delivery import faces,raster
import see


def partsets():
    _,old,g0,m0=read_full(INPUT)
    _,p,g,m=read_full(CANDIDATE)
    return faces(list(old),old,m0),faces(list(p),p,m)


def render():
    see.HERE=HERE
    old,new=partsets()
    model=source()
    scope=np.concatenate([model[k] for k in ("bow_1_0.0","bow_1_1.0","stern_25_0.0","stern_25_0.1","stern_25_1.0","bow_1_0.503","bow_1_0.504")])
    ref=scope,np.tile([128,138,146],(len(scope),1))
    see.compare("V14_锚洞与艏尖.png",[("原 OBJ ×15",*ref),("V13 标记底稿",*old),("V14 存档回读",*new)],[
        ("左舷锚窝和上方红标",[-2.7,6.35,134.12],[-.96,.05,.13],[0.,0.,1.],86.),
        ("右舷斜管口",[2.814,6.63,134.21],[.38,-.50,.77],[1.,0.,0.],110.),
        ("艉环、竖向外板和内槽",[0.,2.60,-137.67],[.64,.10,-.76],[1.,0.,0.],124.),
        ("图示艏尖导缆器",[0.,9.38,142.03],[-.92,.50,-.40],[0.,0.,1.],137.)
    ], (479,281))
    j=json.loads((HERE/"build.json").read_bytes())
    q=np.array(j["bow"][1]["quads"])
    t,c=new
    w,h=800,492
    center=np.array([-2.9,6.37,134.57])
    view=np.array([-1.,0.,0.])
    scale=98.
    frame=raster(t,c,center,view,np.array([0.,0.,1.]),(w,h),scale)
    pen=ImageDraw.Draw(frame)
    coord=np.stack(((q[:,:,2]-center[2])*scale+w*.5,
                    (center[1]-q[:,:,1])*scale+h*.5),axis=-1)
    for c in coord:
        pen.line([tuple(a) for a in np.r_[c,c[:1]]],fill="#b2bac0",width=1)
    frame.save(HERE/"V14_锚窝横竖分板.png")
    see.compare("V14_黄标共边.png",[("V13 原黄标",*old),("V14 共截面",*new)],[
        ("黄标下围带与上壳",[7.32,3.05,105.9],[.95,.16,.16],[0.,0.,-1.],40.),
        ("黄标露沿和上方船壳",[9.06,5.39,94.8],[.98,.103,.08],[0.,0.,-1.],50.)
    ], (510,276))

if __name__=="__main__":
    render()

