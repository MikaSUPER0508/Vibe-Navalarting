from probe import *
from shapely.geometry import MultiPoint
from shapely.ops import unary_union
ps=parts(tree(D/'forward_geometry_final.na')); w={};h={};l={}
for i,p in ps.items():
 if p.get('id')!='701':continue
 a=v(p);low,hi=a[:,1].min(),a[:,1].max();iswood=p.find('color').get('deckType')=='Wooden';at=lambda yy:MultiPoint(a[abs(a[:,1]-yy)<.00006][:,[0,2]]).convex_hull
 if iswood and abs(low-10.378)<.00001:w[i]=at(low)
 if abs(hi-10.381)<.0001 and np.max(a[:,2])>18 and np.min(a[:,2])<55:h[i]=at(hi)
 if abs(hi-10.378)<.0001 and np.max(a[:,2])>18 and np.min(a[:,2])<55:l[i]=at(hi)
sdh=unary_union(list(h.values()));sdl=unary_union(list(l.values()));print('support',len(h),len(l),'ww',len(w),'inter',sdh.intersection(sdl).area)
for i,a in w.items():
 b=a.intersection(sdh).area
 if b>1e-8:print(i,round(a.area,6),round(b,6),round(a.difference(sdh).area,6),[(j,round(g.intersection(a).area,6)) for j,g in l.items() if g.intersection(a).area>1e-8])
