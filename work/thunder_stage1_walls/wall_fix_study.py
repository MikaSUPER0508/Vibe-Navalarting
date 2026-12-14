from revise import V,C
from section_shapes import slice_poly
from flats import plane_patches,convex_cells
from meshops import normal,unit
import numpy as np
from shapely.geometry import Polygon
for key,levels in {
'midfront0':[7.76,7.83,8.1,8.7,11.98,12.01,12.075,12.12,12.21,12.30,12.42,12.61,12.85,12.91],
'bow1':[4.60,4.9,5.2,5.4,5.62,5.75,5.9,6.0,6.14,6.42,6.64],
}.items():
    print(key)
    t=V[C[key]]
    for y in levels:
        p=slice_poly(t,y)
        print(y,[(round(x.area,3),tuple(round(z,3) for z in x.bounds),len(x.exterior.coords),len(x.interiors)) for x in p])
    print('planes')
    for n,d,u,w,poly,faces in plane_patches(t[:,::-1],.32):
        v=np.array(poly.exterior.coords)[:-1];p=v[:,0:1]*u+v[:,1:2]*w+d*n
        if key=='midfront0' and p[:,1].max()<11.97:continue
        print(n.round(2),round(poly.area,3),len(convex_cells(poly)),p.min(0).round(2),p.max(0).round(2))

