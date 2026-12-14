import numpy as np
from model17 import HERE,FILE
from preview17 import chart,set_mesh
from source17 import trilon,named

def crop(t,c):
    a=t.min(1); b=t.max(1)
    mask=(b[:,2]>140.1)&(b[:,1]>8.85)&(a[:,1]<10.8)&(a[:,0]<2.4)&(b[:,0]>-2.4)
    return t[mask],c[mask]

x=named(trilon(),"gsb038_schlieffen_1944_bow")
ref=crop(x,np.tile([130,142,148],(len(x),1)))
demo=crop(*set_mesh(FILE))
chart("V17_导缆器贴合勾边.png",[ref,demo],[
 ("艏尖底座和侧勾边",[0.,9.34,142.53],[-.90,.38,-.18],[0.,0.,1.],149.),
 ("导缆通口及底座俯视",[0.,9.32,142.5],[.21,.89,.11],[0.,0.,-1.],144.)
],616,370,["原 OBJ 的艏尖","V17 贴合后的艏尖"])

