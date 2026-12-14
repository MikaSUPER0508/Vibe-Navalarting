import numpy as np
from shapely.geometry import Polygon

from model17 import STACK,GRAY,METAL,DARK
from inspect_inputs import cut

LEVELS=((8.055,3.20,5.77),(10.285,2.94,5.68),
        (22.63,2.90,5.37),(23.06,3.06,5.63),(24.47,2.83,5.35),(25.58,2.54,5.18))


def capsule(z,cx,wy,lz,n=16):
    # Horizontal rounded rectangle from x=±3 m and the two semicircular
    # ends of the source stack. Shape exponent preserves the long sides.
    t=np.linspace(0.,2*np.pi,n,endpoint=False)+np.pi/n
    x=np.cos(t)
    y=np.sin(t)
    return np.c_[cx+wy*np.sign(x)*abs(x)**.70,z+lz*np.sign(y)*abs(y)**.70]


def build_funnels(e,detail=1):
    for label,z in (("前烟囱",12.31),("后烟囱",-9.72)):
        roof=[]
        level=[]
        for y,x,l in LEVELS:
            # The back stack rises from the after shelter deck.
            roof.append(capsule(z,0.,x,l,12))
            level.append(y if label.startswith("前") or y>10.4 else y-.19)
        cut_ids=[]
        for k,(a,b) in enumerate(zip(roof,roof[1:])):
            lo,hi=level[k:k+2]
            color=DARK if k>=3 else METAL if k in (0,2) else GRAY
            center=np.array([0.,z])
            for j in range(len(a)):
                j1=(j+1)%len(a)
                x=np.array([a[j],a[j1],b[j1],b[j]])
                y=np.array([lo,lo,hi,hi])
                p=np.c_[x[:,0],y,x[:,1]]
                x=center+(x-center)*(.91 if k>=3 else .925)
                q=np.c_[x[:,0],y,x[:,1]]
                cut_ids.append(e.slab(STACK,p,q,color,role=label+("帽内衬" if k>=3 else "成型筒壁与箍带"),armor=10))
        skirt=e.block(STACK,Polygon(roof[0]),level[0]-.18,level[0]+.16,label+"底部承座",GRAY,10)
        # The OBJ cap has an open metal grid, supported by both rim sides.
        top=level[-1]-.06
        bearings=[]
        for x in (-1.10,1.10):
            bearings.append(e.beam(STACK,[x,top,z-4.75],[x,top,z+4.75],.15,.18,label+"口内纵筋",DARK))
        for shift in (-3.43,-1.70,0.,1.70,3.43):
            span=2.33 if abs(shift)>3. else 2.56
            bearings.append(e.beam(STACK,[-span,top,z+shift],[span,top,z+shift],.135,.153,label+"口内横筋",DARK))
        for side in (-1.,1.):
            bearings.append(e.beam(STACK,[side*1.10,top-.02,z-2.52],
                                   [side*2.55,top-.62,z-1.42],.12,.125,label+"帽口斜撑",DARK))
        bearings.append(e.beam(STACK,[-2.58,top-.27,z+.60],[2.58,top-.27,z+.60],
                              .105,.128,label+"横架中承梁",DARK))
        # Side intake trunk, ventilation jacket and service bracket.
        fittings=[]
        for s in (1.,-1.):
            for zz,high in ((z-3.28,19.95),(z+3.30,20.46)):
                fittings+=e.rect(STACK,s*2.77,zz,1.07,1.16,18.05,high,label+"两舷罩壳")
            for zpos in (-3.6,-1.8,1.8,3.6):
                fittings.append(e.beam(STACK,[s*2.65,22.72,z+zpos],[s*2.93,23.11,z+zpos],.16,.155,label+"箍带托脚",METAL))
        e.plan["funnels"].append(dict(name=label,z=z,levels=level,skin=cut_ids,base=skirt,crown=bearings,detail=fittings))

