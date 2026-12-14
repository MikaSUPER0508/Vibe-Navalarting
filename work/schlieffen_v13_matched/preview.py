import json
import numpy as np

from base import HERE, INPUT, CANDIDATE, HULL, HAWSE, read_full, V12
import see
from inspect_inputs import source
from delivery import faces

def get(path):
    _,p,g,m=read_full(path)
    return faces(list(p),p,m)

def render():
    see.HERE=HERE
    old=get(INPUT)
    new=get(CANDIDATE)
    obj=source()
    f=np.concatenate([obj[n] for n in ("bow_1_0.0","bow_1_1.0","stern_25_0.0","stern_25_0.1","stern_25_1.0")])
    ref=f,np.tile([108,119,128],(len(f),1))
    see.compare("V13_艏艉与锚窝.png",[("原 OBJ ×15",*ref),("V12 标注底稿",*old),("V13 共斜截面",*new)],[
        ("艉环与周边竖板",[0,2.55,-137.58],[.55,.03,-.835],[1.,0.,0.],137.),
        ("右舷锚窝表面",[2.53,5.8,134.06],[.89,.08,-.44],[0.,0.,-1.],105.),
        ("右舷凹陷纵深",[2.53,5.8,134.06],[.60,.33,.73],[0.,0.,-1.],108.),
        ("整段艏线与齐平勾边",[1.0,3.0,135.0],[.82,.12,.56],[0.,0.,-1.],24.)
    ], (495,299))

if __name__=="__main__":
    render()

