from inspect_upper import *
from shapely.geometry import Polygon,Point,LineString
from shapely.ops import unary_union
from shapely.affinity import scale
ps=pmap(E.parse(BASE).find('ship'));last=[]
def shape(v):return MultiPoint(v[:,[0,2]]).convex_hull
def show(ids):
 if len(ids)<3:return
 pts=[vert(ps[i]) for i in ids];g=unary_union([shape(a) for a in pts]);x,z,X,Z=g.bounds;cx=(x+X)/2;cz=(z+Z)/2;ell=scale(Point(cx,cz).buffer(1,quad_segs=6),xfact=(X-x)/2,yfact=(Z-z)/2,origin=(cx,cz));print(ids[0],ids[-1],len(ids),np.round([x,z,X,Z],2),np.round([pts[0][:,1].min(),pts[0][:,1].max()],3),'ellipse',round(ell.symmetric_difference(g).area/g.area,3),round(ell.hausdorff_distance(g),3))
for i,p in sorted(ps.items()):
 if p.get('id')!='701' or (not 11945<i<12530):continue
 v=vert(p);lo,hi=v[:,1].min(),v[:,1].max();k=(round(lo,3),round(hi,3));
 if last and (i-last[-1]>1 or key!=k):show(last);last=[]
 last.append(i);key=k
show(last)
for i in [11976,11979,12005,12013,12346,12292,12312,12332,30056,30065,30074]:print(i,vert(ps[i]).round(3))
