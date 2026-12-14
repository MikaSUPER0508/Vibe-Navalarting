import numpy as np
from base import PROJECT,HERE
import see
f=np.load(PROJECT/"work/alaska_v35/stock.npz")
s=np.load(HERE/"source_guides.npz")
out=[]
v=s["gm065_firelead__gm065_48"].copy()
v-=.5*(v.reshape(-1,3).min(0)+v.reshape(-1,3).max(0))
out.append(("施里芬 OBJ 导缆座",v,np.tile([140,146,147],(len(v),1))))
for i in ("1099","1101","538"):
    v=f[i].copy()
    v-=.5*(v.reshape(-1,3).min(0)+v.reshape(-1,3).max(0))
    out.append((i,v,np.tile([140,146,147],(len(v),1))))
see.HERE=HERE
see.compare("导缆件比对.png",out,[("外舷及过缆开口",[0,0,0],[.88,.39,.28],[0.,0.,1.],125.),
                                 ("顶面轮廓",[0,0,0],[.33,.72,-.62],[0.,0.,1.],125.)], (367,270))

