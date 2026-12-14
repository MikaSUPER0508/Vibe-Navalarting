from pathlib import Path
import sys,json,collections,hashlib
D=Path(__file__).resolve().parent;S=D.parent/'petro_funnels_20261116'
sys.path.insert(0,str(S/'_deps'));sys.path.insert(0,str(S))
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union
from building_study import slice_polys
import matplotlib;matplotlib.use('Agg')
import matplotlib.pyplot as plt
inv=json.loads((S/'source_inventory.json').read_text(encoding='utf-8'));assert hashlib.sha256(Path(inv['path']).read_bytes()).hexdigest()==inv['sha256']
src=np.load(S/'source.npz');V=src['v'];F=src['f'];cc=np.load(S/'components.npz');CI=cc['indices'];CL=cc['labels'];O=cc['order']
def tri(rank):return V[F[CI[CL==O[rank]]]]
if __name__=='__main__':
    levels=[4.5,6.5,8.7,9.8,11.0,12.9,13.3,14.5,15.5,16.7,17.7,18.3,19.5,21.0,22.4,23.2]
    combined=np.concatenate([tri(i) for i in [0,1,3,4,6,15,148,237]])
    fig,axs=plt.subplots(2,8,figsize=(24,12));records={}
    for ax,y in zip(axs.flat,levels):
        polys=slice_polys(combined,y);records[str(y)]=[]
        for p in polys:
            xy=np.array(p.exterior.coords);ax.plot(xy[:,0],xy[:,1]);records[str(y)].append(dict(area=p.area,bounds=p.bounds,vertices=len(xy)-1,polygon=xy.tolist()))
        ax.set_aspect('equal');ax.set_xlim(-10,10);ax.set_ylim(-46,25);ax.grid(alpha=.2);ax.set_title(str(y))
        print(y,[(round(p.area,3),tuple(round(a,3) for a in p.bounds),len(p.exterior.coords)-1) for p in polys])
    fig.tight_layout();fig.savefig(D/'architecture_sections.png',dpi=130)
    (D/'architecture_sections.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
    floors=[]
    for rank in [0,1,3,4,6,8,9,10,11,12,13,14,15,34,35,41,44,45,52,59]:
        T=tri(rank);cross=np.cross(T[:,1]-T[:,0],T[:,2]-T[:,0]);area=np.linalg.norm(cross,axis=1)/2;ny=cross[:,1]/np.maximum(2*area,1e-20)
        hist=collections.defaultdict(list)
        for i in np.where(abs(ny)>.9995)[0]:hist[round(float(T[i,:,1].mean()),4)].append(i)
        for y,ix in hist.items():
            if y<6.2 or sum(area[ix])<1.2:continue
            pp=unary_union([Polygon(t[:,[0,2]]) for t in T[ix]])
            floors.append(dict(rank=rank,y=y,area=pp.area,bounds=pp.bounds,triangle_area=sum(area[ix])))
    floors.sort(key=lambda x:(x['y'],x['rank']));(D/'floor_sources.json').write_text(json.dumps(floors,indent=2),encoding='utf-8')
    print('FLOOR SOURCES');print(*floors,sep='\n')
