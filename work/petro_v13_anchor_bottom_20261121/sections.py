from basis import *

from shapely.ops import polygonize
from shapely import get_parts
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def section(tris, z):
    lines=[]
    for t in tris[(tris[:,:,2].min(1)<z)&(tris[:,:,2].max(1)>z)]:
        xys=[]
        for a,b in zip(t,np.roll(t,-1,axis=0)):
            if (a[2]<z)!=(b[2]<z):
                xys.append((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:2])
        if len(xys)==2 and np.linalg.norm(np.subtract(*xys))>1e-7:
            lines.append(LineString(np.round(xys,6)))
    return list(polygonize(union_all(lines,grid_size=1e-6)))


def show(ax, tri, z, color, alpha, dash='-', style='-'):
    for p in section(tri,z):
        x,y=np.array(p.exterior.coords).T
        if p.bounds[2]>1.4:
            if alpha:
                ax.fill(x,y,color=color,alpha=alpha)
            ax.plot(x,y,style,color=color,linewidth=.82)


def plot_sections(tray, all_meshes):
    from study import T,OB
    source=T[np.char.startswith(OB,'rsc043_')]
    source=source[(source[:,:,2].max(1)>102.49)&(source[:,:,2].min(1)<107.01)&
                  (source[:,:,1].max(1)>5.11)&(source[:,:,1].min(1)<6.95)&(source[:,:,0].max(1)>1.3)]
    stations=[102.577,103.185,103.620,103.864,104.182,104.447,104.738,105.07,105.42,105.813,106.53,106.913]
    fig,axes=plt.subplots(3,4,figsize=(16.3,10.4),dpi=105)
    for z,ax in zip(stations,axes.flat):
        for i,p,v,f in all_meshes:
            t=p.get('id')
            col=p.find('color').get('hex').upper()
            if t=='701':
                c='#43869d' if col=='687C88' else '#b69968' if col in ('675B4A','364347') else '#a55b7b'
                show(ax,v[f],z,c,.16)
        show(ax,tray,z,'#24262a',.14)
        projected=[]
        for t in source[(source[:,:,2].min(1)<z)&(source[:,:,2].max(1)>z)]:
            xy=[]
            for a,b in zip(t,np.roll(t,-1,axis=0)):
                if (a[2]<z)!=(b[2]<z):
                    xy.append((a+(b-a)*(z-a[2])/(b[2]-a[2]))[:2])
            if len(xy)==2:
                projected.append(np.array(xy))
        for a in projected:
            ax.plot(a[:,0],a[:,1],'--',color='#da763e',alpha=.67,linewidth=.9)
        ax.set_xlim(1.25,4.14);ax.set_ylim(5.04,7.02)
        ax.grid(alpha=.23);ax.set_title(f'Z {z:.3f}');ax.set_aspect(1)
    fig.tight_layout();fig.savefig(D/'sections.png');plt.close(fig)


def report_floor_and_sides(tray, all_meshes):
    y=np.linspace(5.02,6.90,212);z=np.linspace(102.487,107.013,538)
    yz=np.stack(np.meshgrid(y,z,indexing='ij'),axis=-1).reshape(-1,2)
    far=outside_x(yz,tray);seen=np.zeros(len(yz),dtype=int)
    for i,p,v,f in all_meshes:
        if p.get('id')!='701':
            continue
        x=outside_x(yz,v[f]);w=x>far+1e-6
        far[w]=x[w];seen[w]=i
    found,counts=np.unique(seen,return_counts=True)
    print('visible structural instances in horizontal projection',dict(zip(found.tolist(),counts.tolist())))
    candidates=[]
    for i,p,v,f in all_meshes:
        if p.get('id')!='701':continue
        col=p.find('color').attrib
        if i not in found and v[:,1].max()<5.3:continue
        print(i,col,'range',np.round(v.min(0),5),np.round(v.max(0),5))
        candidates.append(dict(i=i,color=col,vertices=v.tolist(),faces=f.tolist(),seen_count=int((seen==i).sum())))
    write_json(D/'surrounding.json',candidates)


def main():
    _,by,part,(v,f,k)=inputs()
    all_meshes=list(bow_meshes(by))
    plot_sections(v[f],all_meshes)
    report_floor_and_sides(v[f],all_meshes)


if __name__=='__main__':
    main()
