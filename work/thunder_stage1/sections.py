from study import *
from meshops import normal,unit
C=np.load(D/'components.npz')
def section(t,y):
    s=[]
    for a,b in ((0,1),(1,2),(2,0)):
        m=(t[:,a,1]>y)!=(t[:,b,1]>y)
        va=t[m,a];vb=t[m,b]
        loc=(y-va[:,1])/(vb[:,1]-va[:,1])
        s.extend(va+(vb-va)*loc[:,None])
    return np.asarray(s)
for k in ['midfront0','midfront5','midfront118','midfront2','midfront3','midback1','midback2','midback3','midback103','midback90','bow1','stern12']:
    t=V[C[k]];p=np.unique(t.reshape(-1,3),axis=0)
    n=unit(normal(t));areas=np.linalg.norm(normal(t),axis=1)/2
    print(k,'horizontal')
    h=t.mean(1)
    for low in np.arange(p[:,1].min(),p[:,1].max(),.25):
        good=(abs(n[:,1])>.75)&(h[:,1]>=low)&(h[:,1]<low+.25)
        if areas[good].sum()<.3:continue
        print('A',np.round(h[good,1].min(),3),np.round(h[good,1].max(),3),round(areas[good].sum(),1))
    lo,hi=p[:,1].min(),p[:,1].max()
    for y in np.linspace(lo+.05,hi-.05,13):
        s=section(t,y)
        if len(s):print('Sec',round(y,2),s.min(0)[[0,2]].round(2),s.max(0)[[0,2]].round(2))

