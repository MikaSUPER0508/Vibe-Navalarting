from pathlib import Path
import sys,json,collections
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"schlieffen_v14_rectified"))
from stage import read_full, ng, HULL, GAME, V13
from inspect_inputs import cut,crossings
from delivery import raster
from PIL import Image,ImageDraw
from source17 import trilon,named

q=trilon()
front=named(q,"gsb038_schlieffen_1944_midfront")
back=named(q,"gsb038_schlieffen_1944_midback")
bow=named(q,"gsb038_schlieffen_1944_bow")
tail=named(q,"gsb038_schlieffen_1944_stern")

def view():
    scopes=[(np.concatenate([front,back]),[1,16.,5.],[.84,.34,.35],8.5),
            (np.concatenate([front,back]),[0.,20.,4.5],[.12,.94,.33],9.4),
            (front,[0.,15.5,16.],[.74,.25,.56],22.),
            (back,[0.,16.,-11.],[.74,.28,-.59],20.),
            (bow,[0.,9.55,100.],[.95,.31,.22],18.),
            (bow,[0.,9.8,126.],[-.49,.88,.47],24.)]
    result=Image.new("RGB",(1600,1350))
    for j,(f,c,v,s) in enumerate(scopes):
        f=f[(f[:,:,1].max(1)>5.2)&(np.ptp(f[:,:,1],axis=1)<25)]
        p=raster(f,np.tile([126,138,146],(len(f),1)),np.asarray(c),v,[0,0,-1],(800,450),s)
        result.paste(p,((j%2)*800,(j//2)*450))
    result.save(D/"Source_V17.png")

def sections():
    t=np.concatenate([bow,front])
    for z in (80.,82.46,87.06,90.127,91.66,93.195,94.73,96.265,97.8,99.2,100.6,102.,106.,110.,114.):
        f=cut(t,2,z)
        heights=[4.28,5.28,5.38,5.48,5.50,5.63,6.0,6.33,6.63,7.03,7.33,7.68,7.78]
        q=crossings(f,1,heights,0)
        print('widths',z,[round(max(x,default=0),3) for x in q])
    _,p,g,m=read_full(D/"Input_V16.na")
    for i,part in p.items():
        if part.get('id') in ('618','121','122','411','899'):
            import xml.etree.ElementTree as ET
            print('sample',ET.tostring(part,encoding='unicode').strip())
    for i in g['炮座']:
        v,f=m[i]
        print('barbette',i,np.mean(v,axis=0).round(3),v.min(0).round(3),v.max(0).round(3))

if __name__=="__main__":
    sections()
    view()

