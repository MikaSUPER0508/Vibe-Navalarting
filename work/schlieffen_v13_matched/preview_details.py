import numpy as np
from PIL import Image,ImageDraw,ImageFont

from base import CANDIDATE, HAWSE, HERE, HULL, INPUT, WATER, read_full, ng
from delivery import faces,raster
from inspect_inputs import source
import see


def lines(m,p,g):
    count=[]
    for i in g[HULL]+g[WATER]+g[HAWSE]:
        v,f=m[i]
        if p[i].get("id")!="701" or v[:,2].mean()<129.:
            continue
        for pair in f.reshape(6,2,3):
            tri=v[pair[0]]
            n=np.cross(tri[1]-tri[0],tri[2]-tri[0])
            if n[0]<=.08*np.linalg.norm(n):
                continue
            quad=v[np.unique(pair)]
            if quad[:,0].mean()<=.01:
                continue
            edge_ids,uses=np.unique(np.sort(pair[:,[[0,1],[1,2],[2,0]]].reshape(-1,2),axis=1),
                                    axis=0,return_counts=True)
            count.extend(v[edge_ids[uses==1]])
    return np.asarray(count)


def render():
    see.HERE=HERE
    _,p,g,m=read_full(CANDIDATE)
    _,p0,g0,m0=read_full(INPUT)
    hull=faces(list(p),p,m)
    old=faces(list(p0),p0,m0)
    obj=source()
    s=np.load(HERE/"source_guides.npz")
    t=np.concatenate([obj[k] for k in ("bow_1_0.0","bow_1_1.0","stern_25_0.0","stern_25_1.0")]+
                     [s["gm065_firelead__"+q] for q in ("gm065_12","gm065_13","gm065_48","gm065_50")])
    ref=t,np.tile([128,137,143],(len(t),1))
    see.compare("V13_701导缆器.png",[("原 OBJ",*ref),("V13 · 701 构造",*hull)],[
        ("右舷艏导缆座",[3.18,9.15,136.61],[.93,.37,.07],[0.,0.,-1.],142.),
        ("右舷艉导缆座",[4.39,5.87,-125.25],[.92,.36,-.19],[0.,0.,-1.],145.)
    ], (495,270))
    w,h=672,414
    sheet=Image.new("RGB",(2*w+36,h+68),"#111e2a")
    paint=ImageDraw.Draw(sheet)
    font=ImageFont.truetype(see.FONT,19)
    center=np.array([2.,2.55,137.1])
    view=np.array([.93,.05,-.36])
    view/=np.linalg.norm(view)
    right=np.cross([0.,1.,0.],view);right/=np.linalg.norm(right)
    up=np.cross(view,right)
    for k,(name,f,c,paths) in enumerate([("V12 艏段线框",*old,lines(m0,p0,g0)),("V13 艏段共斜截面",*hull,lines(m,p,g))]):
        a=k*(w+12)+12
        panel=raster(f,c,center,view,right,(w,h),39.)
        mask=Image.new("RGBA",(w,h))
        pen=ImageDraw.Draw(mask)
        xy=np.stack(((paths-center)@right*39.+w*.5, h*.5-(paths-center)@up*39.),axis=-1)
        for row in xy:
            pen.line([tuple(pt) for pt in row],fill=(178,215,227,109),width=1)
        sheet.paste(Image.alpha_composite(panel.convert("RGBA"),mask).convert("RGB"),(a,45))
        paint.text((a,10),name,font=font,fill="#e9f1f8")
    sheet.save(HERE/"V13_艏段共斜截面.png")

if __name__=="__main__":
    render()

