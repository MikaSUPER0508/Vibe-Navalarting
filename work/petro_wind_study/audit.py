from pathlib import Path
from collections import Counter
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'petro_v19_windows'))
from wind import *
from probe import read_parts, ng, ROOT, OBJ, sha256
from study import section, connected

BASE=ROOT/'outputs/Petropavlovsk_V20_OBJ_Bridge_Windows.na'
Y0=16.3845
Y1=16.6845

def edges_at_level(tris,y):
    found=set()
    for t in tris:
        v=[tuple(x) for x in t if abs(x[1]-y)<1e-5]
        if len(v)==2:
            found.add(tuple(sorted(v)))
    return sorted(found)

def xzmed(t):
    return ((t[:,0,0]+t[:,1,0]+t[:,2,0])/3,(t[:,0,2]+t[:,1,2]+t[:,2,2])/3)

if __name__=='__main__':
    expected='6e067ad219f29bed13c6d8390690ed485920ddb644290901cb794244fded5c8a'
    assert sha256(BASE.read_bytes()).hexdigest()==expected
    print('OBJ',sha256(OBJ.read_bytes()).hexdigest())
    candidate=M[(M[:,:,1].min(1)>=Y0-1e-5)&(M[:,:,1].max(1)<=Y1+1e-5)]
    for g in connected(candidate):
        lo,hi=g.min((0,1)),g.max((0,1))
        print('GROUP',len(g),lo.round(4),hi.round(4),'y',Counter(np.round(g[:,:,1].ravel(),4)))
    w=M[wind_selection(M)]
    for j,g in enumerate(connected(w),1):
        print('old selection',j,len(g),g.min((0,1)).round(4),g.max((0,1)).round(4))
    for y in (Y0,16.4835,16.584,16.653,16.6635,Y1):
        print('JOINAXIS',y)
        for a,b in edges_at_level(candidate,y):
            if np.linalg.norm(np.array(a)-b)>.08:
                print(np.array([a,b])[:,[0,2]].round(4).tolist())
    _,_,by,groups=read_parts(BASE)
    print('V20 PARTS')
    for i,p in by.items():
        if p.get('id') not in ('701','0'):continue
        y=float(p.find('position').get('y'))
        if not 13.8<y<17.3:continue
        vv,ff=ng.mesh(p)
        lo,hi=vv.min(0),vv.max(0)
        if hi[0]<-5.8 or lo[0]>5.8 or hi[2]<7 or lo[2]>19.5 or hi[1]<16.2 or lo[1]>16.75:
            continue
        if hi[1]-lo[1]<.25 and i<17000:continue
        print(i,p.get('id'),[k for k,s in groups.items() if i in s],lo.round(5).tolist(),hi.round(5).tolist())
        if abs(hi[1]-16.3755)<.0001:
            print('TOP',vv[vv[:,1]>16.3754].round(5).tolist())

