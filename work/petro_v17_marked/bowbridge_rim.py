from geom17 import *
for y in (9.499,10.70,10.827,11.01,12.85):
 for p in section_from_tris(ranked[0],y):
    if p.bounds[-1]>17.8 and p.bounds[1]>4 and p.area>15:
        print(y,np.asarray(p.simplify(.001).exterior.coords).round(4).tolist())
for i in range(16127,16136):
 e=current[i];v,_=ng.mesh(e);print(i,v[:4,[0,2]].round(5).tolist(),v[4:,[0,2]].round(5).tolist())

