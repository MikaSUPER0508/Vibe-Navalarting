from decks import *
from shapely.affinity import scale
a,g=read(HERE.parent/'input.na')
for y, ids in [(10.378,[12467,12471,12475,12479,12481,12483,12485,12487]),(10.406,[62122,62123,62124,62128,62129,62132])]:
 f=polyunion([top(a[i],y) for i in ids]); m=scale(f,xfact=-1,yfact=1,origin=(0,0))
 c=polyunion(footprint_at(a,y).values())
 print(y,f.area, f.bounds, m.intersection(c).area,m.distance(c),[p.area for p in polygons(m.difference(c)) if p.area>1e-5],f.intersection(scale(c,xfact=-1,yfact=1,origin=(0,0))).area)
 for part in [p for p in a if a[p].get('id')=='701' and (y-0.02)<world(a[p])[:,1].max()<(y+.001) and (world(a[p])[:,2].mean()>44 and world(a[p])[:,2].mean()<53)]:
  p=top(a[part],y)
  if p.area:print(part,p.area,p.bounds)
