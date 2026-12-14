import numpy as np
from PIL import ImageDraw,ImageFont
from base import HERE,PROJECT
from delivery import raster

def inspect():
    f=np.load(PROJECT/"work/schlieffen_v10_fair_hull/source_hull.npz")
    low=np.array([-12.,2.5,123.])
    high=np.array([-.015,12.5,144.])
    mats=[]
    for k in f.files:
        if not k.startswith("bow_1_"):
            continue
        one=f[k]
        keep=((one.max(1)>=low)&(one.min(1)<=high)).all(1)
        if not keep.any():
            continue
        one=one[keep]
        mats.append((k,one))
    print('visible groups',len(mats))
    tri=np.concatenate([v for k,v in mats])
    center=np.array([-2.4,6.1,135.2])
    scale=65.
    w,h=1100,620
    bg=np.array([135,141,143])
    for use in ("geometry","labels"):
        col=[]
        for i,(k,t) in enumerate(mats):
            rgb=bg if use=="geometry" or k in ("bow_1_0.0","bow_1_1.0") else np.array([60+(i*47)%164,60+(i*67)%181,35+(i*31)%193])
            col.extend([rgb]*len(t))
        im=raster(tri,np.array(col),center,[-1.,0.,0.],[0.,0.,1.],(w,h),scale)
        draw=ImageDraw.Draw(im)
        font=ImageFont.truetype("C:/Windows/Fonts/consola.ttf",12)
        for y in (3.,4.,5.,6.,7.,8.,9.,10.):
            pos=h*.5-(y-center[1])*scale
            draw.text((20,pos),str(y),font=font,fill="#ffffff")
            draw.line([(56,pos),(1060,pos)],fill="#cccccc",width=1)
        for z in range(128,144):
            pos=w*.5+(z-center[2])*scale
            draw.text((pos,575),str(z),font=font,fill="#ffffff")
            draw.line([(pos,25),(pos,560)],fill="#cccccc",width=1)
        im.save(HERE/f"口位_{use}.png")

if __name__=="__main__":
    inspect()

