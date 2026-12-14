from verify16 import *
y=22.0755
f=next(s for s in B['floors'] if s['y']==y)
target,_=deck_refs(y,f['old_pairs'])
print("bounds",bounds_parts(target),bounds_parts(mask(y)),bounds_parts(objplan(y)))
for rec in B['walls']:
 if rec['tier']!=y:continue
 i=rec['id'];a,b=np.array([rec['a'],rec['b']])
 pts=[Point(p) for p in np.linspace(a,b,13)]
 dist=max(target.distance(p) for p in pts)
 if dist>.12:
    print(i,color(by[i]),np.round([a,b],2),round(dist,3),"nearest",np.round(nearest_points(Point((a+b)/2),target)[1].coords[0],3),"mask",round(mask(y).distance(Point((a+b)/2)),3))

