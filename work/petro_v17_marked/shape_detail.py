from geom17 import *
t=ranked[0]
for y in (13.35001,14.26001,14.34001,14.40001,15.121,15.2239):
 print('SHAPE',y)
 for p in section_from_tris(t,y):
    if p.area>1 and p.bounds[-1]>15:
        print(p.area,np.round(np.asarray(p.simplify(.001).exterior.coords),4).tolist())
q=t[(t[:,:,1].min(1)>14.55)&(t[:,:,1].max(1)<14.98)&(t[:,:,2].max(1)>16.15)]
for tri in q[0:20]:print('window face',tri.round(3).tolist())

