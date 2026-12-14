from pathlib import Path
import sys
from collections import Counter,defaultdict
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_wind_study'))
from fit_cap import M,ng,connected,ROOT,read_parts
from profile import section,glom

V21=ROOT/'outputs/Petropavlovsk_V21_Wind_Deflector.na'

def clip(t,lo,hi):return np.all(t.min(1)<=hi,axis=1)&np.all(t.max(1)>=lo,axis=1)

if __name__=='__main__':
    base=M[clip(M,[2.5,11.5,5.],[6.0,16.3,19.])]
    print('regional',len(base))
    for y,_ in sorted(Counter(np.round(base[:,:,1].ravel(),5)).most_common(100)):
        cols=base[(abs(base[:,:,1]-y)<5e-6).sum(1)>=2]
        if len(cols)<6:continue
        pick=cols[((cols[:,:,1]-y)**2).argsort(axis=1)[:,:2],:] if False else np.array([u[np.abs(u[:,1]-y)<5e-6][:2] for u in cols])
        sides=pick[(pick[:,:,0].min(1)>3.85)&(np.ptp(pick[:,:,2],axis=1)>1.10)]
        if len(sides):
            print('LOD',y,len(cols),np.unique(sides[:,:,[0,2]].reshape(-1,2).round(5),axis=0).tolist())
    for z in [7.5,8.5,9.53,10.5,11.0,11.5,12.5,13.48,13.8,14.5,14.8,15.0]:
        q=section(M,2,z).reshape(-1,2,3)
        yes=(q[:,:,0].min(1)>3.05)&(q[:,:,0].max(1)<5.8)&(q[:,:,1].min(1)>12.95)&(q[:,:,1].max(1)<15.4)
        print('SECTION',z)
        for k in glom(q[yes][:,:,[0,1]]):print(' ',np.round(k,5).tolist())
    tree,s,by,g=read_parts(V21)
    print('V21 relevant')
    for i,p in by.items():
        if p.get('id') not in ('0','701'):continue
        pos=np.array([float(p.find('position').get(a)) for a in 'xyz'])
        if abs(pos[0])>8 or not 9<pos[1]<16 or not 6.2<pos[2]<18.2:continue
        v,f=ng.mesh(p)
        if clip(v[None,:,:],[3.60,12.95,8.8],[5.4,14.50,15.5])[0]:
            print(i,p.get('id'),p.find('color').get('hex'),[k for k,s in g.items() if i in s],v.min(0).round(4).tolist(),v.max(0).round(4).tolist())

