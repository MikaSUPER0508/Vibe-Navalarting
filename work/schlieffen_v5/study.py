from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

import numpy as np


HERE=Path(__file__).resolve().parent
V4=HERE.parent/'schlieffen_v4'
sys.path.insert(0,str(V4))
from survey import GAME, bounds, ng, sha, xyz
from rebuild import HULL,WATER,FLOOR,DECK,RIM,ANCHOR


LIVE=GAME/'施里芬_船体阶段1_V4.na'
REF=GAME/'KMS Württemberg.na'
INPUT=HERE/'Input_V4_User.na'


def load(p):
    ship=ET.parse(p).getroot().find('ship')
    pp={p.get('instanceId'):p for p in ship.findall('part')}
    gg={g.get('name'):g.get('ids').split(',') for g in ship.findall('./partGroups/group')}
    return pp,gg


def tagged(part):
    col=part.find('color')
    return col is not None and col.get('hex','').upper() in ('FF0000','FF0000FF')


def classify(parts, groups):
    mapping=defaultdict(list)
    for group, ids in groups.items():
        for i in ids:
            if i in parts:
                mapping[i].append(group)
    return mapping


def summary(i,e,membership):
    mesh=ng.mesh(e)
    v=mesh[0] if mesh is not None else np.array([xyz(e,'position')])
    t=e.find('color')
    return dict(instance=i,part=e.get('id'),bounds=bounds(v),center=np.round(v.mean(0),5).tolist(),
                color=t.get('hex') if t is not None else None,groups=membership[i],span_m=np.ptp(v,axis=0).tolist(),
                rotation=xyz(e,'rotation'),scale=xyz(e,'scale',1),data=dict(e.find('data').attrib) if e.find('data') is not None else None)


def main():
    if not INPUT.exists():
        shutil.copyfile(LIVE,INPUT)
    pp,gg=load(INPUT);old,oldgroups=load(V4/LIVE.name); rr,rg=load(REF)
    member=classify(pp,gg);oldmember=classify(old,oldgroups); refmember=classify(rr,rg)
    red=[summary(i,e,member) for i,e in pp.items() if tagged(e)]
    missing=[summary(i,e,oldmember) for i,e in old.items() if i not in pp]
    added=[summary(i,e,member) for i,e in pp.items() if i not in old]
    type_change=[(i,pp[i].get('id'),old[i].get('id')) for i in pp.keys()&old.keys() if pp[i].get('id')!=old[i].get('id')]
    refs=[summary(i,e,refmember) for i,e in rr.items() if e.get('id') in ('0','701','1669')]
    hull=[p for p in refs if p['center'][1]<14 and p['span_m'][1]>.075]
    tip=max(p['bounds'][1][2] for p in hull)
    cutoff=tip-38
    reference=[p for p in refs if p['bounds'][1][2]>cutoff and p['center'][1]<14]
    report=dict(input_sha=sha(INPUT),live_sha=sha(LIVE),ref_sha=sha(REF),old_sha=sha(V4/LIVE.name),
                base_parts=len(pp),reference_parts=len(rr),reference_types=Counter(e.get('id') for e in rr.values()),
                reference_groups=rg,marked=red,deleted_from_v4=missing,new_in_v4=added,type_change=type_change,
                reference_bow=reference, group_counts={k:len(v) for k,v in gg.items()})
    (HERE/'Study.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Files',len(pp),len(rr),'marks',len(red),'deleted',len(missing),'new',len(added),'type change',len(type_change))
    print('Groups',report['group_counts'])
    for title,values in (('MARKED',red),('DELETED',missing),('NEW',added)):
        grouped=defaultdict(list)
        for entry in values:
            grouped[','.join(entry['groups'])].append(entry)
        for label, entries in grouped.items():
            print(title,label,len(entries),bounds(np.asarray([p['bounds'] for p in entries]).reshape(-1,3)),
                  [str(p['instance']) for p in entries][:70])
    print('REF',tip,Counter(p['part'] for p in reference),Counter(p['color'] for p in reference).most_common(16),list(rg))
    print('Reference submerged broad solids')
    for p in sorted(reference,key=lambda q:q['center'][2]):
        if p['bounds'][1][1]<=.10 and p['span_m'][1]>1.2 and p['span_m'][0]>1.3 and p['span_m'][2]>.5:
            print(p['instance'],p['part'],p['color'],p['bounds'],p['data'])
    print('Reference prow segments')
    for p in sorted(reference,key=lambda q:q['center'][2]):
        if p['bounds'][1][2]>=tip-12 and p['span_m'][1]>.10 and p['span_m'][2]>.18:
            print(p['instance'],p['part'],p['color'],p['bounds'],p['data'])


if __name__=='__main__':
    main()
