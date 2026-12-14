from pathlib import Path
import sys,json,hashlib,shutil,collections
import xml.etree.ElementTree as E
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'petro_funnels_20261116/_deps'))
sys.path.insert(0,str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'))
import numpy as np
import native_geometry as ng
P=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/V10_Bow_Stars.na'
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
if not (D/'input.na').exists():
    shutil.copy2(P,D/'input.na')
    (D/'input_source.json').write_text(json.dumps(dict(path=str(P),sha256=digest(P)),indent=2),encoding='utf-8')
R=E.parse(D/'input.na');parts=R.findall('./ship/part');rows=[]
for p in parts:
    result=ng.mesh(p)
    r=dict(instanceId=p.get('instanceId'),id=p.get('id'),color=p.find('color').attrib if p.find('color') is not None else {},flags={k:v for k,v in p.attrib.items() if k not in ('id','instanceId')})
    if result:
        v,f=result;r.update(lo=v.min(0).tolist(),hi=v.max(0).tolist(),center=v.mean(0).tolist())
    rows.append(r)
by={r['instanceId']:r for r in rows};groups=[]
for g in R.findall('./ship/partGroups/group'):
    ids=g.get('ids','').split(',');rr=[by[i] for i in ids if i in by and 'lo' in by[i]]
    groups.append(dict(attributes=g.attrib,parts=len(rr),lo=np.min([r['lo'] for r in rr],axis=0).tolist() if rr else None,hi=np.max([r['hi'] for r in rr],axis=0).tolist() if rr else None,color_counts=dict(collections.Counter(r['color'].get('hex') for r in rr))))
report=dict(parts=len(parts),types=dict(collections.Counter(p.get('id') for p in parts)),maximum_instance_id=max(int(p.get('instanceId')) for p in parts),sha256=digest(D/'input.na'),ship_attributes=R.find('ship').attrib,groups=groups,parts_detail=rows)
(D/'input_inventory.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='parts_detail'},ensure_ascii=False,indent=2))
print('all ship child tags',collections.Counter(x.tag for x in R.find('ship')))
print('above deck native parts',sum(r.get('lo',[0,-999])[1]>4.2 for r in rows))
