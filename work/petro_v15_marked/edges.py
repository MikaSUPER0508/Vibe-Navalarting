from base import *
from shapely.ops import nearest_points
from shapely.geometry import MultiPoint
for y,z in [(8.5755,-8),(8.5755,-10),(17.5755,9),(10.8255,11),(6.3255,-36),(13.0755,9),(6.05,36)]:
 f=next(f for f in report['floors'] if f['y']==y)
 print('LEVEL',y,z)
 for nm,src,key in [('orig',pre,'old'),('cur',by,'new')]:
    ids=[i for p in f['pieces'] for i in p[key] if i in src]
    geom=union_all([flat_top(src[i],y) for i in ids])
    print(nm,geom.intersection(LineString([(-15,z),(15,z)])).simplify(.001))
 for i,e in by.items():
    tag=tags.get(str(i),'') or report['added'].get(str(i),'')
    if not tag.startswith(('bulwark','retained_solid_wall_end','longitudinal_superstructure')):continue
    v,fc=ng.mesh(e)
    if v[:,1].min()<=y+.03 and v[:,1].max()>y-.065 and v[:,2].min()<z<v[:,2].max() and abs(v[:,1].max()-y)<1.5:
        print(i,tag,np.round(v.min(0),3),np.round(v.max(0),3))
from studies_dummy import nothing

