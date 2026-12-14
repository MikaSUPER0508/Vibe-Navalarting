from pathlib import Path
import sys,numpy as np
from shapely.geometry import LineString,Polygon
from shapely.ops import unary_union,polygonize
import shapely
D=Path(__file__).resolve().parent
sys.path.append(str(D.parent/'thunder_stage1'))
from build import V,C,HULL
from meshops import normal,unit

def slice_poly(t,y,resolution=.003):
    p=[];idx=[]
    for a,b in ((0,1),(1,2),(2,0)):
        ok=(t[:,a,1]>y)!=(t[:,b,1]>y)
        u,v=t[ok,a],t[ok,b]
        alpha=(y-u[:,1])/(v[:,1]-u[:,1])
        p.extend((u+(v-u)*alpha[:,None])[:,[0,2]])
        idx.extend(np.flatnonzero(ok))
    groups={}
    for i,x in zip(idx,p):
        groups.setdefault(i,[]).append(tuple(np.round(x/resolution)*resolution))
    lines=[LineString(a) for a in groups.values() if len(a)==2 and a[0]!=a[1]]
    if not lines:return []
    polys=list(polygonize(unary_union(lines)))
    m=max([p.area for p in polys],default=0)
    return [p for p in polys if p.area>max(.017,m*.0005)]

def survey():
    checks={
      'midfront0':[3.64,4,4.3,5.1,5.96,6.02,6.8,7.64,7.76,7.83,7.89,8.03,8.30,8.37,8.43,8.68,8.86,9.03,9.22,10.11,10.31,10.404,10.55,10.75,11.15,11.49,11.59,11.97,12.,12.1,12.35,12.8],
      'midback1':[3.65,4,5.7,5.81,5.878,5.928,5.949,5.97,6.3,6.89,6.99],
      'midfront118':[10.55,11.5,12.5,13.2,15],
      'midfront2':[14.53,15.03,15.5,15.7,15.775],
      'midback2':[5.86,5.94,6.04,6.38,6.65,6.78,6.86],
      'stern12':[3.7,4.75,5.82],
      'midback90':[3.68,4.4,5.87],
      'midback101':[6.82,7.0,7.95],
    }
    for key,yy in checks.items():
        t=V[C[key]]
        print(key)
        for y in yy:
            p=slice_poly(t,y)
            print(y,[(round(a.area,2),tuple(round(b,2) for b in a.bounds),len(a.interiors)) for a in sorted(p,key=lambda x:-x.area)[:10]])
    from verify import raster,color
    from PIL import Image
    t=V[C['midfront3']]
    im,_=raster(t,[color(HULL)]*len(t),[0,0,-1],[0,1,0],(-12.2,-4.,5.8,12.4),75)
    im.save(D/'funnel_side.png')
    im,_=raster(t,[color(HULL)]*len(t),[0,0,1],[1,0,0],(4.,12.2,-2.,2.),75)
    im.save(D/'funnel_top.png')

if __name__=='__main__':survey()

