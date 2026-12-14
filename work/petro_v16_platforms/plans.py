from basis import *
from study import T,MAT,OB
from contact_checks import surveyed_openings
from find_openings import planar_obj,steps_near,hole_data
struct=[(i,e,bounds(e)) for i,e in by.items() if e.get('id') in ('0','701') and vec(e,'position')[1]>1.5 and abs(vec(e,'position')[2])<52]
for s in P15['floors']:
 y=s['y'];pairs=s['base_finish']
 ids=[i for i,j in pairs if i in by]
 area=closed([flat_top(by[i],y) for i in ids])
 support=[]
 for i,e,(lo,hi) in struct:
    if hi[1]-lo[1]>.15 and y-.155<hi[1]<y+.007:
        fp=flat_top(e,hi[1])
        if not fp.is_empty and fp.intersection(area).area>.001:support.append((i,note(i),round(hi[1]-y,4),fp))
 thick=closed([p for _,_,_,p in support])
 ff=box(-12,0,12,26)
 obj=planar_obj(y).intersection(ff)
 print('Y',y,'current',round(area.area,1),'support',round(thick.intersection(area).area,1),Counter((n,dy) for i,n,dy,fp in support).most_common(6),'fore',bounds_parts(area.intersection(ff)),'OBJ',bounds_parts(obj))
 if y==8.5755:print('mouth',bounds_parts(thick.intersection(box(-4,-5,4,5))),bounds_parts(area.intersection(box(-4,-5,4,5))),bounds_parts(planar_obj(y).intersection(box(-4,-5,4,5))))
print('old holes',[(y,np.round(p.bounds,2).tolist()) for y,p,_ in surveyed_openings()])
for ob in np.unique(OB):
 if 'ladder' in ob.lower():
    verts=T[OB==ob].reshape(-1,3);print(ob,verts.min(0).round(2),verts.max(0).round(2))
print('prefabs')
with np.load(parent.AUD/'local_prefabs.npz') as npz:
 for k in ['1277','1278','1279','1280']:
    if 'v'+k in npz:print(k,npz['v'+k].min(0),npz['v'+k].max(0))
print('groups',[(g.get('name'),len(s)) for g,s in groups(root)])

