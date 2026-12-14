from basis import *
from study import T as TRI, MAT, OB
cache=np.load(parent.REF/'components.npz') if hasattr(parent,'REF') else np.load(D.parent/'petro_funnels_20261116/components.npz')
ranked={k:TRI[cache['indices'][cache['labels']==j]] for k,j in enumerate(cache['order'][:70])}
ranks={6.3255:[1],8.5755:[0],10.8255:[0,3],13.0755:[0],15.3255:[0],17.5755:[0,6,11],19.776:[0],22.0755:[0,4],28.8255:[9],30.75:[34],33.1395:[8]}
def panelplan(r,y):
 t=ranked[r];q=t[(np.ptp(t[:,:,1],axis=1)<.002)&(abs(t[:,:,1].mean(1)-y)<.002)]
 return closed([Polygon(tr[:,[0,2]]) for tr in q])
def objplan(y):
 return closed([panelplan(r,y+d) for r in ranks.get(y,[]) for d in [0,-.0495]])
if __name__=='__main__':
 for y,rs in ranks.items():
    print(y,'plan',bounds_parts(objplan(y).intersection(box(-10,-3.5,10,27))))
    for r in rs:
        t=ranked[r];t=t[np.ptp(t[:,:,1],axis=1)<.003];vs,ns=np.unique(np.round(t[:,:,1].mean(1),3),return_counts=True)
        print(r,[(round(a,3),n) for a,n in zip(vs,ns) if abs(a-y)<.19])
 for y in (8.5755,17.5755,19.776):
    g=objplan(y)
    print(y,[(z,np.round(np.array(width_intervals(g,z)),2).tolist()) for z in [-3.4,-2,0,1.8,3.0,4.5,6.8,7.2,8.2,9.,11.,13.,16.]])

