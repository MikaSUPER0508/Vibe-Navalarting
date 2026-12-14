from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np
from shapely.geometry import LineString,Polygon,box
from shapely.ops import polygonize,unary_union
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
s=np.load(D/'source.npz');V=s['v'];F=s['f'];C=np.load(D/'components.npz');ix=C['indices'];labs=C['labels'];order=C['order']
def slice_polys(T,y):
    tt=T[(T[:,:,1].min(1)<y)&(T[:,:,1].max(1)>y)];seg=[]
    for t in tt:
        ps=[]
        for a,b in zip(t,np.roll(t,-1,axis=0)):
            if abs(b[1]-a[1])<1e-10:continue
            u=(y-a[1])/(b[1]-a[1])
            if 0<=u<=1:ps.append((a+(b-a)*u)[[0,2]])
        if len(ps)>=2 and np.linalg.norm(ps[0]-ps[1])>1e-6:seg.append(LineString(np.round(ps[:2],5)))
    pp=[Polygon(p.exterior) for p in polygonize(unary_union(seg)) if p.area>.02];pp.sort(key=lambda p:-p.area)
    out=[]
    for p in pp:
        if not any(q.buffer(.0001).covers(p) for q in out):out.append(p)
    return out
if __name__=='__main__':
    ys=[6.5,7.5,8.57,9.,10.,11.,12.,13.,15.,17.,19.,21.,22.5,23.2]
    T=V[F[ix[(labs==order[0])|(labs==order[3])]]]
    fig,axs=plt.subplots(2,7,figsize=(20,10));data={}
    for ax,y in zip(axs.flat,ys):
        pp=slice_polys(T,y);data[str(y)]=[list(p.exterior.coords) for p in pp if p.bounds[1]<-7]
        print(y,[(round(p.area,3),tuple(round(a,3) for a in p.bounds),len(p.exterior.coords)-1) for p in pp if p.bounds[1]<-7])
        for p in pp:
            xy=np.array(p.exterior.coords);ax.plot(xy[:,0],xy[:,1])
        ax.set_aspect('equal');ax.set_xlim(-6,6);ax.set_ylim(-38,-7);ax.grid(alpha=.2);ax.set_title(str(y))
    fig.tight_layout();fig.savefig(D/'building_sections.png',dpi=130)
    (D/'building_sections.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
