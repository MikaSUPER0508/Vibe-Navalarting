from basis17 import *
from objgeom import ranked, TRI, MAT, OB, cache, objplan
from shapely.ops import polygonize
def section_from_tris(tris, y):
    segments=[]
    for tri in tris:
        rel=tri[:,1]-y
        points=[]
        for a,b in ((0,1),(1,2),(2,0)):
            if rel[a]*rel[b]<0:
                q=tri[a]+(tri[b]-tri[a])*(-rel[a]/(rel[b]-rel[a]))
                points.append(np.round(q[[0,2]],6))
        if len(points)==2 and not np.array_equal(*points):segments.append(LineString(points))
    return list(polygonize(segments))
if __name__=='__main__':
    t=TRI[(TRI[:,:,1].max(1)>7)&(TRI[:,:,2].min(1)<26)&(TRI[:,:,2].max(1)>-26)&(TRI[:,:,1].min(1)<31)&(abs(TRI[:,:,0]).min(1)<7)]
    np.savez_compressed(D/'obj_bridge.npz',tris=t)
    print('objs',Counter(OB).most_common(70))
    print(cache.files)
    print('yellow vertices',ng.mesh(current[16075])[0].round(5).tolist())
    print('types',[(i,current[i].get('id'),current[i].attrib,vec(current[i],'scale')) for i in list(current) if current[i].get('id') in ('801','802','808','810','1277')][0:14])
    for k in [0,3,4,6,11]:
        t=ranked[k]
        print(k,len(t),t.min((0,1)).round(3),t.max((0,1)).round(3))
        for y in [10.84,13.09,15.34,17.56,17.6,18,18.4,18.8,19.8,21.9,22,22.1,22.3,22.6,22.9,23.2]:
            rings=section_from_tris(t,y)
            if rings:print('slice',y,[(round(q.area,3),len(q.exterior.coords),np.round(q.bounds,3).tolist()) for q in rings if q.area>.15])

