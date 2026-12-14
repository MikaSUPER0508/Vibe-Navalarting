from objgeom import *
sys.path.insert(0,str(D.parent/'petro_funnels_20261116'))
from building_study import slice_polys
for r in (4,6,11,9,34,8):
 t=ranked[r];v=t.reshape(-1,3)
 print('rank',r,v.min(0).round(3),v.max(0).round(3))
 for y in [17.5755,17.65,18.2,22.0755,22.1,22.4]:
    if v[:,1].min()<y<v[:,1].max():print(y,bounds_parts(union_all(slice_polys(t,y))))
for f in P15['floors']:
 y=f['y']
 if y>16 and y<24:
    print('WALL',y,[(i, bbox(e)) for i,e in by.items() if note(i)==f'bulwark_{y}' and vec(e,'position')[2]>0][:3])

