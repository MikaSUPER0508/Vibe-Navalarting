from check_v41 import *
from shapely import points, distance, get_coordinates
from build_v37 import distances, track_surfaces

_,ship,p=read(MODEL); gs=group_ids(ship)
wood_ids=[i for i in gs['Deck'] if p[i].get('id')=='701' and p[i].find('color').get('hex')=='503435']
wood={i:top_faces(B.triangles(p,[i])) for i in wood_ids}
for i in (*PORT,*STARBOARD):
    result=[]
    faces=top_faces(B.triangles(p,[i]))
    for a in faces:
        lo,hi=a.min(0),a.max(0)
        pa=Polygon(a[:,[0,2]])
        for j,bb in wood.items():
            for b in bb:
                if not np.all((b.min(0)<=hi+.001)&(b.max(0)>=lo-.001)):
                    continue
                c=pa.intersection(Polygon(b[:,[0,2]]))
                if c.area<1e-10:
                    continue
                d=plane(a)-plane(b)
                xy=np.asarray(c.exterior.coords)[:-1]
                q=clip(clip(xy,d,.001),-d,.001)
                if len(q)>=3:
                    area=Polygon(q).area
                    if area>1e-7:result.append((j,round(area,8),np.round(q.min(0),5),np.round(q.max(0),5)))
    if result:print(i,result)
for run in B.decks(p,gs):
    if run['support']!='Deck Edges':continue
    nodes=B.profiles(run,p)
    print('rails',run['label'],run['ids'],run.get('span'),nodes.round(5).tolist(),[B.rail_radius(p[i]) for i in run['ids']])
