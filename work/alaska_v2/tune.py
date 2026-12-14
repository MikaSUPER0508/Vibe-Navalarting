from check import *
from fair_fit import fair_underwater
from refit import apply_hull,marked_grid

_,base=get_parts(INPUT)
before=world_by_id(base)
initial=marked_grid(before)
marks=[i for i,p in base.items() if p.find("color").get("hex")=="00FF00"]
for aft,bow,lim,l2,bounded in [(1,1,1.35,.42,False),(1,1,1.35,.42,True),(1.5,1,1.7,.42,True),
                               (1.5,1,2.,.42,True),(2.15,1,2.,.42,True),(2.25,1,2.4,.42,True),
                               (1.6,.7,2.4,.30,True),(1.6,1.35,2.4,.55,True),(1.6,1.8,2.4,.55,True)]:
    revised=fair_underwater(initial,aft,bow,lim,l2,bounded)
    c,d,m={},set(),{}
    apply_hull(before,revised,initial,c,d,m)
    after={i:c.get(i,p) for i,p in before.items() if i not in d}
    stats=angular_results(before,after,marks)
    show=lambda d:[round(x,2) for x in d["v2"].values()]
    dx=abs(initial-revised)[:,:,0]
    print((aft,bow,lim,l2,bounded),show(stats["aft"]),show(stats["bow"]),
          "aft displacement p99/max",round(np.quantile(dx[:26],.99),2),round(dx[:26].max(),2))
