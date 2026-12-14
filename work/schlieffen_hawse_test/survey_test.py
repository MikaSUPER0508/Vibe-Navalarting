from collections import Counter
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
PROJECT = WORK.parent
V7 = WORK/'schlieffen_v7'
sys.path.insert(0,str(V7))
from survey_v7 import ng, GAME, sha
from check_v6 import resolved
from shapely import Point, Polygon
from build_v7 import ring_angles, unit

REF = PROJECT/'OUTPUT/Grozovoi_V52/Grozovoi_V52.na'
BASE = GAME/'施里芬_船体阶段1_V7.na'
PLAN = V7/'Build.json'


def main():
    data=json.loads(PLAN.read_bytes());parts,groups,meshes=resolved(BASE,True)
    print('BASE',sha(BASE),len(parts),'nominal',data['candidate'])
    for stage,a in data['regions'].items():
        print('\n',stage)
        for k in ('mouth','exit','pipe','circular_mouth','circular_deck_rim'):
            value=a[k]
            print(k,value if isinstance(value,dict) else np.asarray(value).round(3).tolist())
        members={i for _,i in data['added'][stage]}
        for group,ids in groups.items():
            selected=members&set(ids)
            if selected:
                counts=Counter((parts[i].get('id'),parts[i].find('color').get('hex')) for i in selected)
                print(group, counts)
        if stage!='BowL':
            print('fixtures',[(i,np.round(np.asarray(f).mean(0),3).tolist()) for g,i,f in data['exposed_faces'][stage]
                              if parts[i].find('color').get('hex')=='565D60'])
            a0,b0=np.asarray(a['pipe']['endpoints_m']);axis=unit(b0-a0)
            for tag,end in (('mouth',a0),('circular_deck_opening',b0)):
                t,frame=ring_angles(a[tag],end,axis);uv=(t-end)@frame
                area=Polygon(uv);o=Point(0,0);print(tag,'valid',area.is_valid,area.contains(o),'radius',o.distance(area.boundary),
                    'axial ranges',((t-end)@axis).min(),((t-end)@axis).max())
    p,_,m=resolved(REF)
    for i in ('11897','11970','12043'):
        v,_=m[i];lo,hi=v.min(0)-.45,v.max(0)+.45
        close=[j for j,res in m.items() if res is not None and np.all(res[0].max(0)>=lo) and np.all(res[0].min(0)<=hi)]
        print('V52',i,p[i].find('rotation').attrib,p[i].find('armor').attrib,'ends',
              v[np.arange(len(v))<4].mean(0).round(4).tolist(),
              Counter((p[j].get('id'),p[j].find('color').get('hex')) for j in close if p[j].find('color') is not None).most_common(12))
        print('blue liners:',[(j,m[j][0].min(0).round(3).tolist(),m[j][0].max(0).round(3).tolist())
              for j in close if p[j].get('id')=='701' and p[j].find('color').get('hex')=='0E2744'][:10])


if __name__=='__main__':
    main()
