from geom17 import *
from bearing import section
from layout import mask
cats={int(i):k for key in ('added','changed') for i,k in b16[key].items()}
ys=[8.5755,10.8255,13.0755,15.3255,17.5755,19.776,22.0755]
for y in ys:
 layer=next(r for r in b16['floors'] if r['y']==y)
 allfloor=closed([flat_top(current[i],y+.01) for i in layer['finish'] if i in current])
 if y in (13.0755,15.3255,17.5755):
    print('GAPS',y,'at fore',bounds_parts(objplan(y).intersection(box(-4,12,4,20)).difference(allfloor)))
 print('seams',y,[i for i,e in current.items() if cats.get(i,note(i)).startswith(('front_bulwark','stairwell_solid')) and e.get('id')=='701' and 3<vec(e,'position')[2]<21 and ((abs(bounds(e)[0,1]-(y-.1))<.03 and footprint(e).area<.035) or (bounds(e)[1,1]>=y-.0003 and bounds(e)[0,1]<y-.5 and footprint(e).area>.08))])
 if y==13.0755:
    for i,e in current.items():
        if e.get('id')!='701':continue
        lo,hi=bounds(e)
        if hi[2]<11 or lo[2]>19 or hi[1]<12.9 or lo[1]>15.31 or max(abs(lo[0]),abs(hi[0]))>4.6: continue
        if 2.2>hi[1]-lo[1] and not cats.get(i,'').endswith('solid'):continue
        print('target',i,cats.get(i,note(i)),bbox(e))
for y in (12.9,13.05,13.081,13.35,13.7,14.1,14.4,14.65,14.9,15.12,15.27,15.31):
 for k in [0,6]:
    t=ranked[k]
    ls=section_from_tris(t,y)
    ps=[p for p in ls if p.bounds[-1]>12 and p.area>1]
    print('fore OBJ',k,y,[(round(p.area,3),np.round(p.bounds,3).tolist(),len(p.exterior.coords)) for p in ps])

