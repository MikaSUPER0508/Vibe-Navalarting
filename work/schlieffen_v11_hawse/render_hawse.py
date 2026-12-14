import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from common import CANDIDATE, HERE, INPUT, read_full
from delivery import faces, raster
from edit import unit

FONT = "C:/Windows/Fonts/msyh.ttc"


def clipped(t, rgb, middle, normal, upper, lower):
    local = (t-middle) @ normal
    inside = (t.max(1)>=lower).all(1) & (t.min(1)<=upper).all(1)
    t, rgb, local = t[inside], rgb[inside], local[inside]
    all_in = local.max(1)<=.000003
    partly = (local.min(1)<0.) & ~all_in
    new, paint = [t[all_in]], [rgb[all_in]]
    for tri, color, side in zip(t[partly],rgb[partly],local[partly]):
        pts = []
        for j,k in ((0,1),(1,2),(2,0)):
            if side[j]<=0.:
                pts.append(tri[j])
            if side[j]*side[k]<0.:
                pts.append(tri[j]+(tri[k]-tri[j])*side[j]/(side[j]-side[k]))
        for j in range(1,len(pts)-1):
            new.append(np.asarray(pts)[[0,j,j+1]][None,:])
            paint.append(color[None,:])
    return np.concatenate(new), np.concatenate(paint)


def main():
    _, parts, _, mesh = read_full(CANDIDATE)
    _, p0, _, m0 = read_full(INPUT)
    t, colors = faces(list(parts), parts, mesh)
    before, old_colors = faces(list(p0), p0, m0)
    spec = json.loads((HERE/"build.json").read_bytes())["openings"]
    w,h = 510,320
    img = Image.new("RGB",(3*(w+12)+12,40+3*(h+36)), "#111e2a")
    d = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT,19)
    rowfont = ImageFont.truetype(FONT,14)
    titles = ("V10 外观","V11 整件进出环口","V11 沿锚管剖开")
    for j in range(3):
        d.text((14+j*(w+12),9),titles[j],font=font,fill="#e8f0f6")
    for k,a in enumerate(spec):
        low, high = np.asarray(a["axis"])
        side = -1. if a["name"].endswith("左舷") else 1.
        bow = a["name"].startswith("艏")
        target = (low+high)*.5 + ([.39*side,.35,0.] if bow else [0.,.39,-.41])
        view = [.95*side,.43,.36] if bow else [.22,.51,-.90]
        horizontal = [0,0,-side] if bow else [1,0,0]
        direction = unit(high-low)
        normal = unit(np.array([side,0.,0.])-direction*side*direction[0])
        ct, cc = clipped(t,colors,low,normal,np.maximum(low,high)+2.5,np.minimum(low,high)-2.5)
        y = 42+k*(h+36)
        d.text((13,y),a["name"],font=rowfont,fill="#becddb")
        look = [(before,old_colors,target,view,horizontal,66. if bow else 54.),
                (t,colors,target,view,horizontal,66. if bow else 54.),
                (ct,cc,(low+high)*.5,normal,[0.,0.,-side],67. if bow else 56.)]
        for j,(geometry,palette,center,view,right,scale) in enumerate(look):
            tile = raster(geometry,palette,center,view,right,(w*2,h*2),scale*2.)
            img.paste(tile.resize((w,h),Image.Resampling.LANCZOS),(12+j*(w+12),y+23))
    img.save(HERE/"锚洞环口与内构剖面.png")


if __name__=="__main__":
    main()