import numpy as np
from shapely.geometry import Polygon
from shapely import STRtree,union_all
def join(cells):
    # Remove transverse seams between nearly collinear adjacent strips. The
    # replacement has four corners, with a 0.25 mm outer boundary limit.
    if len(cells)<2:return cells
    batch=[Polygon(q) for q in cells]
    for _ in range(12):
        tree=STRtree(batch);seen=set();result=[];saved=0
        for i,p in enumerate(batch):
            if i in seen:continue
            seen.add(i)
            for j in tree.query(p.buffer(.00001)):
                if j in seen:continue
                u=union_all([p,batch[j]],grid_size=.000001)
                if u.geom_type!='Polygon' or u.interiors:continue
                q=u.simplify(.00022,preserve_topology=True)
                if len(q.exterior.coords)!=5 or q.convex_hull.area-q.area>1e-8:continue
                if q.symmetric_difference(u).area>min(.0003,.006*u.area):continue
                if not q.is_valid:continue
                p=q;seen.add(j);saved+=1
                break
            result.append(p)
        batch=result
        if not saved:break
    return [np.array(p.exterior.coords)[:-1] for p in batch]

