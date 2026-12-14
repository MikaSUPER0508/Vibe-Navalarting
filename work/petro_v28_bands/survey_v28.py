from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_v25_detail'))
from check import *
from mast_survey import T,G
D=Path(__file__).resolve().parent
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Petropavlovsk_V27_Bridge_Rails_and_Low_Aft_Rails.na'
C=D/'input.na'
OLD=ROOT/'outputs/Petropavlovsk_V27_Bridge_Rails_and_Low_Aft_Rails.na'
OUT=ROOT/'outputs/Petropavlovsk_V28_Funnel_Rings.na'
BANDS=np.array([14.9475,16.1475,17.3475])
if __name__=='__main__':
    tree,ship,b,g=read_parts(C)
    old=read_parts(OLD)[2]
    print('BASE',len(b),fp(C),fp(LIVE),fp(SRC),'prior',len(old))
    print('DIFF',len(b.keys()-old.keys()),len(old.keys()-b.keys()),sum(signature(b[i])!=signature(old[i]) for i in old.keys()&b.keys()))
    print('groups',[(n.get('hotkey'),n.get('name'),len(n.get('ids','').split(','))) for n in ship.findall('partGroups/group')])
    for i,p in b.items():
        c=vec(p)
        if (int(p.get('id')) in range(1513,1538) or
            (abs(c[0])<3.1 and 12<c[1]<19.35 and (-4.25<c[2]<4.25 or -26.5<c[2]<-18.15) and p.get('id') in ('0','701'))):
            m=load_mesh(p);desc=''
            if m is not None:
                v,f=m
                if p.get('id') in ('0','701') and np.ptp(v[:,1])<.025:continue
                desc=(v.min(0).round(5).tolist(),v.max(0).round(5).tolist())
            print('P',i,p.get('id'),col(p),c.round(6),[k for k in g if i in g[k]],desc,
                  p.find('data').attrib if p.get('id')=='0' else vec(p,'scale').round(6).tolist())
    for z,name in [(0,'fore'),(-22.5,'aft')]:
        ids=clip(T,[-2.53,13,z-3.75],[2.53,18.46,z+3.75])
        print('OBJ',name,sorted(Counter(G[ids]).items()))
        t=T[ids & (G=='HP_MidBack_2')]
        if len(t)==0:t=T[ids]
        v=np.unique(t.reshape(-1,3),axis=0)
        v=v[(abs(v[:,0])<2.52)&(abs(v[:,2]-z)<3.75)&(v[:,1]>13)&(v[:,1]<18.42)]
        yy,ct=np.unique(np.round(v[:,1],4),return_counts=True)
        for y,j in zip(yy,ct):
            if j<7:continue
            q=v[abs(v[:,1]-y)<.00006]
            print(y,j,q.min(0).round(4).tolist(),q.max(0).round(4).tolist())
