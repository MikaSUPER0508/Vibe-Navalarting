from info import *
import shapely as sh
m=survey_mesh(p)
def floors(y):
 ids=[i for i,(t,l,h) in m.items() if abs(h[1]-y)<.0001 and color(p[i])=='707B7F']
 a=section(m,ids,y-.003).buffer(.0001).buffer(-.0001).simplify(.002)
 print(y,[(round(q.area,2),np.round(q.bounds,2).tolist()) for q in polygon_parts(a) if q.area>.005])
 if y==18.334:
  print(sh.to_wkt(a.intersection(box(0,-18,9,20)),rounding_precision=3)[:1800])
for y in [18.334,12.778,10.381]:floors(y)
print(verts(p[1270]))
print(ET.tostring(p[62197]))
for i,u in p.items():
 if u.get('id') in ['1293','1294','1295'] and 80<xyz(u)[2]<103 and xyz(u)[0]>0:print(i,posts(u)[[0,-1]])
