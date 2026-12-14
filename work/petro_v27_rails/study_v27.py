from pathlib import Path
import sys
D=Path(__file__).resolve().parent
P=D.parent/'petro_v26_rails'
sys.path.insert(0,str(P))
from plan import *
from build_v25 import in_plan
D=Path(__file__).resolve().parent
C=D/'source.na'
OUT=ROOT/'outputs/Petropavlovsk_V27_Bridge_Rails_and_Low_Aft_Rails.na'
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V26_Marked_Platform_Rails.na'
generated=ROOT/'outputs/Petropavlovsk_V26_Marked_Platform_Rails.na'
_,_,cur,groups=read_parts(C)
_,_,prev,_=read_parts(generated)
old_info=json.loads((P/'verification.json').read_text())
green=old_info['ids']['green_roof']
def active(changed):
    for i in changed:
        if i in cur:
            p=cur[i]
            print(i,p.get('id'),col(p),vec(p).round(6),vec(p,'rotation').round(5),vec(p,'scale').round(5))
        else:print('MISSING',i)

if __name__=='__main__':
    print('Base',len(cur),fp(C))
    print('removed',prev.keys()-cur.keys(),'added',cur.keys()-prev.keys())
    print('changed')
    active([i for i in cur if i not in prev or signature(cur[i])!=signature(prev[i])])
    print('GREEN as of current base')
    active(green)
    print('BRIDGE')
    for i,p in cur.items():
        c=vec(p)
        if not (9.5<c[1]<18.1 and -.2<c[2]<12.7 and 0<abs(c[0])<6.2):continue
        if int(p.get('id')) in (*range(793,835),1277,1278,1279,1280,318):
            active([i])
    for n,view in enumerate([(-1,.64,-.72),(-1,.52,.63),(-1,.77,-.28),(-1,.62,.23)]):
        im,buf=projection(cur,[-6.35,8.75,3.5],[.12,18.9,11.6],view,[-2.68,13.5,6.9],930,900,93,stock)
        d=ImageDraw.Draw(im)
        for i in np.unique(buf):
            if i<1:continue
            yy,xx=np.nonzero(buf==i)
            if len(xx)<85:continue
            p=cur[i]
            if p.get('id') not in ('0','701') or col(p)=='503435':
                d.text((xx.mean(),yy.mean()),str(i),fill='#E9D273',stroke_width=1,stroke_fill='#2E3E4B')
        im.save(D/f'view{n}.jpg',quality=88)
