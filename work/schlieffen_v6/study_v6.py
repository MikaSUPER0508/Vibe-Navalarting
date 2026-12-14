from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
V5=HERE.parent/'schlieffen_v5'
sys.path.insert(0,str(V5))
from study import load,tagged,classify,summary
from survey import GAME,ng,sha,bounds

LIVE=GAME/'施里芬_船体阶段1_V5.na'
INPUT=HERE/'Input_V5_User.na'
FORMER=V5/LIVE.name


def record():
    if not INPUT.exists():
        shutil.copyfile(LIVE,INPUT)
    live,groups=load(INPUT)
    old,_=load(FORMER)
    ownership=classify(live,groups)
    marked=[summary(i,e,ownership) for i,e in live.items() if tagged(e)]
    deleted=sorted(old.keys()-live.keys(),key=int)
    extra=sorted(live.keys()-old.keys(),key=int)
    print(sha(INPUT),len(live),Counter(e.get('id') for e in live.values()),'marks',len(marked),'deleted',len(deleted),'new',len(extra))
    regions=defaultdict(list)
    for p in marked:
        x,y,z=p['center']
        regions[(tuple(p['groups']), 'bow' if z>100 else 'stern' if z<-100 else 'midship')].append(p)
    for (group,where),p in regions.items():
        print(group,where,len(p),bounds(np.array([q['bounds'] for q in p]).reshape(-1,3)))
        for row in sorted(p,key=lambda r:(r['center'][2],r['center'][1])):
            print(row['instance'],row['part'],np.round(row['center'],4).tolist(),row['bounds'])
    (HERE/'Study.json').write_text(json.dumps(dict(sha256=sha(INPUT),parts=len(live),marked=marked,
                                                 deleted=deleted,extra=extra),ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    record()
