from pathlib import Path
import sys
import numpy as np

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'petro_armor_box'))
from survey import E, ng, parse

def triangles(path):
    _,p=parse(path)
    ans=[]
    for part in p.values():
        result=ng.mesh(part)
        if result is not None:
            v,f=result
            ans.append(v[f])
    return np.concatenate(ans)

def ortho(triangles, horizontal, vertical, normal, bounds, step):
    u0,u1,v0,v1=bounds
    u=u0+np.arange(int(np.ceil((u1-u0)/step)))*step+step*.413
    v=v0+np.arange(int(np.ceil((v1-v0)/step)))*step+step*.617
    img=np.full((len(v),len(u)),-np.inf)
    t=triangles @ np.column_stack((horizontal,vertical,normal))
    low=t[:,:,:2].min(1)
    high=t[:,:,:2].max(1)
    raster=(low[:,0]<u[-1])&(high[:,0]>u[0])&(low[:,1]<v[-1])&(high[:,1]>v[0])
    for tri,L,H in zip(t[raster],low[raster],high[raster]):
        i,j=u.searchsorted([L[0]-1e-8,H[0]+1e-8])
        k,l=v.searchsorted([L[1]-1e-8,H[1]+1e-8])
        if i==j or k==l:continue
        a,b,c=tri
        d,e=b-a,c-a
        det=d[0]*e[1]-d[1]*e[0]
        if abs(det)<1e-10:continue
        P=u[i:j][None,:]-a[0]
        Q=v[k:l][:,None]-a[1]
        xy=(P*e[1]-Q*e[0])/det
        xz=(Q*d[0]-P*d[1])/det
        hit=(xy>=-1e-8)&(xz>=-1e-8)&(xy+xz<=1+1e-8)
        vals=a[2]+xy*d[2]+xz*e[2]
        cell=img[k:l,i:j]
        np.maximum(cell,np.where(hit,vals,-np.inf),out=cell)
    return u,v,img

base=triangles(here/'input.na')
new=triangles(here.parents[1]/'outputs/Petropavlovsk_V30_Hull_Refined.na')
X,Y,Z=np.eye(3)
for name,horizontal,vertical,normal,bounds,step in (
        ('port',Z,Y,-X,(-114,115,-8.1,7.2),.10),
        ('starboard',Z,Y,X,(-114,115,-8.1,7.2),.10),
        ('top',Z,X,Y,(-114,115,-12,12),.10),
        ('bottom',Z,X,-Y,(-114,115,-12,12),.10),
        ('bow',X,Y,Z,(-12,12,-8.1,7.2),.10),
        ('stern',X,Y,-Z,(-12,12,-8.1,7.2),.10),
        ('upper quarter',Z,(X-Y)/np.sqrt(2),(X+Y)/np.sqrt(2),(-74,63,-13,12),.10),
        ('lower quarter',Z,(X+Y)/np.sqrt(2),(X-Y)/np.sqrt(2),(-74,63,-13,12),.10)):
    u,v,a=ortho(base,horizontal,vertical,normal,bounds,step)
    _,_,b=ortho(new,horizontal,vertical,normal,bounds,step)
    finite=np.isfinite(a)&np.isfinite(b)
    miss=np.isfinite(a)^np.isfinite(b)
    delta=np.zeros(a.shape)
    delta[finite]=b[finite]-a[finite]
    diff=finite & (np.abs(delta)>.0002)
    print(name,'hits',finite.sum(),'silhouette difference',miss.sum(),
          'depth >0.2mm',diff.sum(),'range',delta.min(),delta.max(),flush=True)
    if diff.any():
        rows,cols=np.where(diff)
        xyz=(u[cols,None]*horizontal+v[rows,None]*vertical+a[diff,None]*normal)
        print('  coords of orig',xyz.min(0).round(4),xyz.max(0).round(4),flush=True)
