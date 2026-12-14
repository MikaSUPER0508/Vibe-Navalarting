from architecture import *
for cid in [24123,24235,24285,25330,24911,25025,26332,27158,25738]:
 r=next(r for r in C if r['id']==cid);T=V[F[r['ix']]];y=(r['lo'][1]+r['hi'][1])/2
 print(cid,'bounds',r['lo'],r['hi'],'slices',[(round(p.area,2),len(p.exterior.coords)) for p in slice_polys(T,y)])
