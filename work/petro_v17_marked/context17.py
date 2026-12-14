from basis17 import *
from objgeom import ranked, objplan
from shapely.geometry import box,Point
cats={int(i):k for key in ('added','changed') for i,k in b16[key].items()}
def desc(e,i):
    return (i,e.get('id'),color(e),str(cats.get(i,note(i))),bbox(e) if e.get('id') in ('701','0') else vec(e,'position').round(3).tolist())
print('yellow',*[desc(e,i) for i,e in current.items() if color(e)=='D9AE2E'])
for i in [284,15965,16726]:
 print('changed',desc(original[i],i),desc(current[i],i))
for i in sorted(original.keys()-current.keys()):
 print('deleted',desc(original[i],i))
for i,e in sorted(current.items()):
 typ=e.get('id');p=vec(e,'position');cat=cats.get(i,note(i))
 if ((typ=='0' and -.2<p[0]<.2 and 2<p[2]<22 and 7<p[1]<36) or
     (note(i) in ['tower_neck','tower_house','forward_tower_core','forward_upper_aft_case','forward_bridge_level_2','forward_bridge_level_3','forward_lower_bridge'] and typ in ['701','0'])):
    print('bridge',desc(e,i))
for k,t in list(ranked.items())[:43]:
 lo=t.min((0,1));hi=t.max((0,1))
 if lo[2]>-6 and hi[2]<34 and hi[1]>11:
    print('OBJ',k,len(t),np.round([lo,hi],3).tolist())

