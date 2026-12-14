import numpy as np
from PIL import ImageDraw,ImageFont
from base import HERE, PROJECT
from delivery import raster
from apertures import cross2
from edit import unit

def local():
    f=np.load(PROJECT/"work/schlieffen_v10_fair_hull/source_hull.npz")["bow_1_0.0"]
    t=f[(f[:,:,0].min(1)>1.1)&(f[:,:,1].min(1)>4.3)&(f[:,:,1].max(1)<8.05)&(f[:,:,2].min(1)>132.)&(f[:,:,2].max(1)<136.)]
    v,i=np.unique(t.reshape(-1,3).round(5),axis=0,return_inverse=True)
    return f,t,v,i.reshape(-1,3)

def label():
    f,t,p,ids=local()
    lx=8 # about 8px for each label
    vcenter=np.array([-3.20,6.67,134.08])
    w,h,s=1120,730,252.
    small=p[(p[:,1]>6.11)&(p[:,1]<7.6)&(abs(p[:,2]-134.00)<1.22)]
    for name,cam in (("侧视",np.array([-1.,0.,0.])),("朝管口",np.array([-.65,-.22,.73]))):
        right=np.array([0.,0.,1.])
        up=np.cross(cam,right)
        if up[1]<0:
            up=-up
        # raster uses positive right and flips both camera/handedness as necessary
        im=raster(f,np.tile([140,146,147],(len(f),1)),vcenter,cam,right,(w,h),s)
        if name=="侧视":
            draw=ImageDraw.Draw(im)
            font=ImageFont.truetype("C:/Windows/Fonts/consola.ttf",14)
            for i,v in enumerate(p):
                if v[1]<6.07 or v[1]>7.58 or abs(v[2]-134.)>1.24:
                    continue
                x=w*.5+(v[2]-vcenter[2])*s
                y=h*.5-(v[1]-vcenter[1])*s
                draw.ellipse((x-2,y-2,x+2,y+2),fill="gold")
                draw.text((x+3,y-8),str(i),font=font,fill="white",stroke_width=1,stroke_fill="#26363f")
        im.save(HERE/f"管标_{name}.png")
    axis=unit(np.array([.6,-1.8,2.6]))
    center=np.array([3.24,6.61,134.12])
    for i in (57,59,60,67,68,71,72,75,76,80,81,82,84,86):
        v=p[i]
        print(i,v,round((v-center)@axis,4))

if __name__=="__main__":
    label()

