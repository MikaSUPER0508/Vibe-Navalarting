from basis17 import *
from study import T,OB,split_components
opts=json.loads((D/'pair_options.json').read_text('utf8'))
for j in (7,8,9,11,13):
    r=opts[j]
    t=T[r['ids']]
    print(j,r['bounds'])
    for idx in split_components(t,5):
        sub=t[idx];lo,hi=sub.min((0,1)),sub.max((0,1))
        print(len(idx),lo.round(3),hi.round(3),'id',min(r['ids'][i] for i in idx))

