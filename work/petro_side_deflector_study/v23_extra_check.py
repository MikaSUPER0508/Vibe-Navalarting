from assemble_v23 import *
from v23_verify import tmesh
from v22_collision import pair_coll
from v22_verify import first
_,_,by,_=read_parts(OUT)
v=json.loads((D/'v23_verification.json').read_text(encoding='utf-8'))
new={int(i):name for i,name in v['roles'].items()}
small=[i for i,k in new.items() if k=='blue_small_rib']
folds=[i for i,k in new.items() if k=='blue_small_fold']
issues=[]
hits=0
for z in range(0,len(small),5):
    rib=small[z:z+5]
    among=[(a,b) for a in rib for b in folds if pair_coll(ng.mesh(by[a]),ng.mesh(by[b]))]
    if not among:issues.append((rib,[ng.mesh(by[a])[0].mean(0).round(5).tolist() for a in rib]))
    else:hits+=1
print('short ribs touching outer fold',hits,'of',len(small)//5,'exceptions',issues)
for i in [15578,15595]:
    p=by[i]
    v,f=ng.mesh(p)
    print(i,v[:4].round(5).tolist())
for key in ('blue_lower_join','red_rail_footing'):
    print(key,[(i,ng.mesh(by[i])[0].min(0).round(5).tolist(),ng.mesh(by[i])[0].max(0).round(5).tolist()) for i,k in new.items() if k==key])

