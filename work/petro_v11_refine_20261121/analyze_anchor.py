from survey import D,load,ng,vec
import numpy as np
from shapely import union_all,get_parts
from shapely.geometry import Polygon,Point,LineString
from shapely.ops import polygonize
import json
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

root,by=load(D/'input.na')
native=np.load(D/'local_native_preview_mesh.npz')

def local_mesh(e):
    result=ng.mesh(e)
    if result is not None:return result
    part=e.get('id')
    if 'v'+part not in native:return None
    v=vec(e,'position')+(native['v'+part]*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
    f=native['f'+part]
    if np.prod(vec(e,'scale'))<0:f=f[:,[0,2,1]]
    return v,f

def slice_native(mesh,z):
    v,f=mesh
    t=v[f]
    t=t[(t[:,:,2].min(1)<z)&(t[:,:,2].max(1)>z)]
    segments=[]
    for tri in t:
        p=[]
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            if (a[2]<z)!=(b[2]<z):
                p.append((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:2])
        if len(p)==2 and np.linalg.norm(np.subtract(*p))>2e-7:
            segments.append(LineString(np.round(p,6)))
    return union_all(list(polygonize(union_all(segments,grid_size=1e-6))),grid_size=1e-6)

def anchor_ids():
    black=[];attachments=[];surround=[]
    for i,e in by.items():
        m=local_mesh(e)
        if m is None:continue
        v=m[0];lo=v.min(0);hi=v.max(0)
        if lo[2]>107.1 or hi[2]<102.4 or hi[1]<5.2:continue
        if e.get('id')=='701' and e.find('color').get('hex')=='323232' and lo[2]>102.498 and hi[2]<107.002:
            black.append(i)
        elif e.get('id') in ['894','1194','228','175','6']:
            attachments.append(i)
        elif e.get('id')=='701':
            surround.append(i)
    return black,attachments,surround

def main():
    black,attach,surround=anchor_ids()
    print('dark',len(black),black)
    print('anchor equipment intersecting region')
    for i in attach:
        v,f=local_mesh(by[i]);print(i,by[i].get('id'),np.round(v.min(0),4),np.round(v.max(0),4))
    fig,axes=plt.subplots(3,5,figsize=(21,10))
    stations=[102.5002,102.8,103.25,103.5998,103.9001,104.1751,104.43,104.7501,105.02,105.3251,105.65,105.9001,106.32,106.6334,106.9998]
    data={}
    for z,ax in zip(stations,axes.flat):
        a=union_all([slice_native(local_mesh(by[i]),z) for i in black],grid_size=1e-6)
        data[str(z)]=[]
        for ids,col,alpha in [(surround,'#426170',.3),(black,'#343434',.65),(attach,'#d05235',.6)]:
            for i in ids:
                sec=slice_native(local_mesh(by[i]),z)
                for p in get_parts(sec):
                    if p.geom_type=='Polygon':
                        xy=np.array(p.exterior.coords);ax.fill(*xy.T,color=col,alpha=alpha,lw=.3)
        for p in get_parts(a):
            if p.geom_type=='Polygon':
                data[str(z)].append(list(p.exterior.coords))
        ax.set_xlim(.75,4.3);ax.set_ylim(5.28,7.4);ax.set_aspect('equal');ax.set_title(str(z));ax.grid(alpha=.2)
    fig.tight_layout();fig.savefig(D/'anchor_sections.png',dpi=130)
    (D/'anchor_study.json').write_text(json.dumps(dict(black=black,attachments=attach,surround=surround,sections=data),indent=2),'utf8')

if __name__=='__main__':
    main()
