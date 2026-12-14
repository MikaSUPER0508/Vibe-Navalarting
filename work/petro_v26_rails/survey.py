from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v25_detail'))
from check import *
D=Path(__file__).resolve().parent
from collections import Counter
from mast_survey import T,G,connected
BASE=D/'source.na'
L=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V25_Mast_Details_and_708_Rails.na'
OLD=ROOT/'outputs/Petropavlovsk_V25_Mast_Details_and_708_Rails.na'
stock=np.load(D.parent/'petro_v25_detail'/'stock.npz')
loA=np.array([-7.,23.55,-22.])
hiA=np.array([7.,25.7,-14.1])
loB=np.array([-6.,9.5,-.1])
hiB=np.array([6.,20.1,12.5])
if __name__=='__main__':
    _,_,b,g=read_parts(BASE)
    old=read_parts(OLD)[2]
    print('SOURCE',len(b),fp(BASE),fp(L),flush=True)
    print('DIFF',len(b.keys()-old.keys()),len(old.keys()-b.keys()),
          sum(signature(old[i])!=signature(b[i]) for i in old.keys()&b.keys()))
    print('COLORS',Counter(col(p) for p in b.values()))
    for i,p in b.items():
        h=col(p); c=vec(p)
        if len(h)==6:
            r,green,blue=bytes.fromhex(h)
            if green>r*1.38 and green>blue*1.28 and green>80:
                print('GREEN',i,p.get('id'),h,c.round(5),flush=True)
    for name,lo,hi,ctr,sc in [('aft',loA,hiA,[0,24.38,-18.27],97),('bridge',loB,hiB,[0,14.45,6.2],59)]:
        print('REGION',name)
        ymesh=[]; 
        for i,p in b.items():
            c=vec(p)
            if not np.all(c>=lo-[4,3,4]) or not np.all(c<=hi+[4,3,4]):continue
            m=load_mesh(p,stock)
            code=int(p.get('id'))
            if m is None:
                if np.all(c>=lo) and np.all(c<=hi): print('UNKNOWN',i,code,col(p),c.round(5))
                continue
            v,f=m
            a,bhi=v.min(0),v.max(0)
            if np.any(a>hi) or np.any(bhi<lo):continue
            if name=='aft' or 795<=code<=835 or bhi[1]-a[1]<.32:
                print('P',i,code,col(p),a.round(5),bhi.round(5),vec(p).round(5),vec(p,'rotation').round(3),flush=True)
        for j,view in enumerate([(-1,.19,0),(.9,.35,-.6),(-.44,1,-.34)]):
            im,buf=projection(b,lo,hi,view,ctr,1260,830,sc,stock)
            pic=ImageDraw.Draw(im)
            for i in set(buf.ravel()):
                if i<1:continue
                y,x=np.nonzero(buf==i)
                if len(y)<68:continue
                p=b[i];h=col(p)
                if (name=='aft' or int(p.get('id')) in range(795,833) or h=='503435'):
                    pic.text((x.mean(),y.mean()),str(i),fill='#8FEFE4' if p.get('id') in [str(j) for j in range(795,835)] else '#FFE66D',stroke_width=1,stroke_fill='#253043')
            im.save(D/f'{name}_{j}.jpg',quality=87)
