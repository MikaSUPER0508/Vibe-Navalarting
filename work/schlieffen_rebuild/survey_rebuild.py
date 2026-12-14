from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/'work/schlieffen_v7'))
from survey_v7 import GAME, OBJ, ng, sha
from check_v6 import resolved
from sections import source_arrays, components

USER=GAME/'施里芬_船体阶段1_V7_雷暴锚洞试验.na'
PREVIOUS=ROOT/'outputs/Schlieffen_V7_AnchorTest'/USER.name
INPUT=HERE/'Input_User.na'


def bounds(v):
    return np.round([v.min(0),v.max(0)],5).tolist()


def deck_inventory(parts,group,meshes):
    stats=defaultdict(list)
    for i in group:
        if meshes[i] is None:
            continue
        v,f=meshes[i]
        label=(parts[i].get('id'),v[:,2].mean() > 100.,v[:,2].mean() < -100.)
        stats[label].append((i,v))
    result={}
    for key,batch in stats.items():
        v=np.concatenate([q for _,q in batch]);result[str(key)]=[len(batch),bounds(v)]
    return result


def main():
    if not INPUT.exists():
        with INPUT.open('xb') as stream:
            stream.write(USER.read_bytes())
    p,g,m=resolved(INPUT);old,og,om=resolved(PREVIOUS)
    print('input',sha(INPUT),len(p),'old',sha(PREVIOUS),len(old))
    same=set(p)&set(old);changed=[i for i in same if ET.tostring(old[i])!=ET.tostring(p[i])]
    print('removed',len(old.keys()-p.keys()),'added',len(p.keys()-old.keys()),'different',len(changed),changed[:30])
    for k in g.keys()|og.keys():
        print(k,'old',len(og.get(k,[])),'new',len(g.get(k,[])), deck_inventory(p,g.get(k,[]),m))
    records={}
    for group in ('实体船壳','四层水线','甲板底板','甲板饰面','齐平勾边','锚窝与锚筒','甲板上方结构'):
        ids=g.get(group,[])
        values=[(i,bounds(m[i][0])) for i in ids if m.get(i) is not None]
        records[group]=values
        for sign in [-1,1]:
            z=lambda q: max(np.array(q[1])[:,2]*sign)
            print(group,sign,sorted(values,key=z,reverse=True)[:14])
    print('unresolved',[(i,e.get('id'),e.find('position').attrib) for i,e in p.items() if m[i] is None])
    print('greens / red',Counter(e.find('color').get('hex') for e in p.values() if e.find('color') is not None and e.find('color').get('hex').upper() in ('FF0000','00FF00','FFFF00','00FFFF')))
    print('upper raw component inventory')
    v,o,primary=source_arrays()
    for name in ('midfront_255_0','midback_60_0','bow_1_0','stern_25_0'):
        for i,w in enumerate(primary[name][:12]):
            print(name,i,len(w),bounds(w.reshape(-1,3)))
    for (name,mat),f in o.items():
        if name.endswith(('_255_1','_60_1','_60_3')):
            print(name,[(j,len(q),bounds(q.reshape(-1,3))) for j,q in enumerate(components(v[f])[:16])])
    (HERE/'Survey.json').write_text(json.dumps(dict(input_sha256=sha(INPUT),source_sha256=sha(OBJ),parts=len(p),ranges=records,
        removed=sorted(old.keys()-p.keys(),key=int),added=sorted(p.keys()-old.keys(),key=int),changed=sorted(changed,key=int)),ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
