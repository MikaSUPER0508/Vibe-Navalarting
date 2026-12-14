from rebuild_hull import *
from verify_hull import basic,view_source,raster,SIDE,TOP
from scipy.spatial import cKDTree
from PIL import Image
from loft import x_raw
import numpy as np
from collections import Counter
s,cols=view_source()
ht,hc,hg,hv,ids,hi=basic(OUT/NAME)
for side,lim in [(SIDE,(-69,68,-6.,7.)),(TOP,(-68,69,-7,7))]:
    a,ad=raster(s,cols,side,16,lim)
    b,bd=raster(ht,hc,side,16,lim)
    ms=np.isfinite(ad)&np.isfinite(bd)
    e=np.full(ad.shape,0.)
    e[ms]=abs(ad[ms]-bd[ms])
    print('bounds',lim,'both',ms.sum())
    for j in np.linspace(lim[0],lim[1]-8,17):
        k0=round((j-lim[0])*16);k1=k0+128
        z=e[:,k0:k1];p=ms[:,k0:k1]
        print(round(j,1),np.percentile(z[p],[95,99,100]).round(3),int((z>.75).sum()),int((np.isfinite(ad[:,k0:k1])^np.isfinite(bd[:,k0:k1])).sum()))
    cs=np.stack([np.clip(e/.6,0,1)*255,np.zeros_like(e),255*(np.isfinite(ad)^np.isfinite(bd))],axis=-1).astype('uint8')
    Image.fromarray(cs).save(D/('diff_side.png' if side==SIDE else 'diff_top.png'))
for z in [43.,47.,50.5,52.,53.,54.,55.,56.,56.7,57.,57.3,57.7,58.,58.1,58.25]:
    x,y=limits(z);h,dk,r=profile(z)
    print('z',z,'edge',round(x,3),round(y,3),'top',round(deck_raw(z,0),3),'side',[(yy,round(x_raw(z,yy),3)) for yy in (2.24,3.,3.7,4.,4.5,5.)])
sel=T[(T[:,:,2].mean(1)>49)&(T[:,:,2].mean(1)<54)&(T[:,:,1].min(1)<-4.45)]
print('sonar root',len(sel),sel.min((0,1)),sel.max((0,1)))

