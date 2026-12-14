from info import *
import shapely as sh,inspect
m=survey_mesh(p)
def cut(y,b):
 ids=[i for i,(t,l,h) in m.items() if l[1]<y<h[1] and box(*l[[0,2]],*h[[0,2]]).intersects(b)]
 a=section(m,ids,y).intersection(b).simplify(.002)
 print(y,Counter((p[i].get('id'),color(p[i])) for i in ids),sh.to_wkt(a,rounding_precision=3)[:670])
for y in [10.377,10.379,10.387]:cut(y,box(0,36,10,53))
for y in [18.33,18.336]:cut(y,box(0,-12,8,15))
for y in [20.728,20.74]:cut(y,box(3,21.9,5.2,23.1))
for i in [1261,1268,1259]:print(i,verts(p[i]))
print(inspect.getsource(slab))
