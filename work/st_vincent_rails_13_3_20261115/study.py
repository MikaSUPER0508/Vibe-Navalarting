from pathlib import Path
import collections,hashlib,json,sys,xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
import audit_na

model=audit_na.load_model(HERE/'input/original.na')
groups=collections.defaultdict(list)
for g in model.groups:
    for pid in audit_na.member_ids(g.get('ids','')):groups[pid].append(g.get('name'))
rows=[];floors=[];thin=[]
for pid,p in model.parts.items():
    m=ng.mesh(p)
    color=p.find('color')
    row=dict(pid=pid,type=p.get('id'),color=dict(color.attrib) if color is not None else {},groups=groups[pid])
    if m is not None:
        v,f=m;lo,hi=v.min(0),v.max(0);extent=hi-lo
        row.update(bounds=[lo.tolist(),hi.tolist()],center=v.mean(0).tolist())
        if extent[1]>.5 and max(extent[[0,2]])<.18 and lo[1]>4:
            thin.append(row)
        # Native upward triangles (surface footprint and height interpolation).
        ts=[];area=0.
        for face in f:
            t=v[face];n=np.cross(t[1]-t[0],t[2]-t[0]);ln=np.linalg.norm(n)
            if ln>1e-10 and n[1]/ln>.95:
                projected=abs(n[1])/2
                if projected>1e-8:ts.append(t.tolist());area+=projected
        if ts and area>.12 and lo[1]>4:
            floors.append(row|dict(projected_area=area,triangles=ts))
    rows.append(row)
(HERE/'parts.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
(HERE/'floor_candidates.json').write_text(json.dumps(floors,ensure_ascii=False,indent=2),'utf-8')
(HERE/'existing_stanchions.json').write_text(json.dumps(thin,ensure_ascii=False,indent=2),'utf-8')
(HERE/'input_audit.json').write_text(json.dumps(model.report,ensure_ascii=False,indent=2),'utf-8')
print('INPUT',model.report['sha256'],'parts',len(rows),'thin posts',len(thin),'floor candidates',len(floors))
print('THIN',[(r['pid'],r['type'],r['color'],np.round(r['bounds'],4).tolist()) for r in thin[:35]])
for category in ('Deck and edging','Superstructure'):
    subset=[r for r in floors if category in r['groups']]
    buckets=collections.defaultdict(list)
    for r in subset:
        lo,hi=np.array(r['bounds'])
        buckets[(round(hi[1],3),r['color'].get('hex'),round(hi[1]-lo[1],3))].append(r)
    print('FLOORS',category)
    for k,rs in sorted(buckets.items()):
        if len(rs)>2 or sum(r['projected_area'] for r in rs)>10:
            print(k,'n',len(rs),'area',round(sum(r['projected_area'] for r in rs),3),
                'zrange',np.round([min(r['bounds'][0][2] for r in rs),max(r['bounds'][1][2] for r in rs)],3).tolist(),
                'ids',[r['pid'] for r in rs[:18]])
old=Path('../st_vincent_bulwarks_20261115/HMS St Vincent V13.2 - Flared Bulwarks and Decks.na')
old=HERE/old
if old.exists():
    prev=audit_na.load_model(old)
    changed=[pid for pid in prev.parts.keys()&model.parts.keys() if audit_na.signature(prev.parts[pid])!=audit_na.signature(model.parts[pid])]
    added=sorted(model.parts.keys()-prev.parts.keys());removed=sorted(prev.parts.keys()-model.parts.keys())
    print('USER CHANGES since delivered13.2',dict(changed=changed,added=added,removed=removed))
    for pid in added+changed[:5]:print('CHANGED PART',ET.tostring(model.parts[pid],encoding='unicode'))
