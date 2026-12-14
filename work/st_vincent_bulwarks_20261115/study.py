from pathlib import Path
import collections, hashlib, json, sys, xml.etree.ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
SKILL = Path(r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts')
if (HERE/'tools').is_dir():SKILL=HERE/'tools'
sys.path.insert(0, str(SKILL))
import native_geometry as ng

root = ET.fromstring((HERE/'input/original.na').read_bytes())
parts = root.findall('./ship/part')
groups = root.findall('./ship/partGroups/group')
memberships = collections.defaultdict(list)
for g in groups:
    for pid in g.get('ids','').split(','):
        if pid.strip(): memberships[int(pid)].append(g.get('name'))

rows = []
for p in parts:
    m = ng.mesh(p)
    color = p.find('color')
    row = dict(instanceId=int(p.get('instanceId')), type=p.get('id'), color=dict(color.attrib) if color is not None else {},
        groups=memberships[int(p.get('instanceId'))], attributes=dict(p.attrib))
    if m is not None:
        v,f=m
        row.update(bounds=[v.min(0).tolist(),v.max(0).tolist()], center=v.mean(0).tolist(), volume=ng.volume(v,f))
        if row['color'].get('hex') in ('FFFF00','FF0000','00FF00'):
            row['vertices']=v.tolist()
    rows.append(row)

(HERE/'parts.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),'utf-8')
print('parts',len(rows),'supported',sum('bounds' in r for r in rows),'maxID',max(r['instanceId'] for r in rows))
for col in ('FFFF00','FF0000','00FF00'):
    selected=[r for r in rows if r['color'].get('hex')==col]
    b=np.array([r['bounds'] for r in selected])
    print(col,len(selected),'bounds',np.round([b[:,0].min(0),b[:,1].max(0)],6).tolist())
    buckets=collections.defaultdict(list)
    for r in selected:
        lo,hi=np.array(r['bounds'])
        buckets[(round(lo[1],3),round(hi[1],3),round(hi[1]-lo[1],3))].append(r['instanceId'])
    print('height buckets',dict(buckets))
    if col!='FF0000':
        for r in selected: print(r['instanceId'],np.round(r['bounds'],6).tolist(),r['groups'])

for pid in (3819,3820,3827,3828,2870,2876,4386,568):
    p=next(p for p in parts if int(p.get('instanceId'))==pid)
    print('EXAMPLE',pid,ET.tostring(p,encoding='unicode').strip())

views = {
    'overview': [[170,125,150],[0,0,13],240,1800,1100],
    'aft_upper': [[55,150,80],[0,95,12],57,1600,1200],
    'yellow_reference': [[8,125,14],[1.4,117.2,8.4],4.7,1300,1100],
    'fore_upper': [[50,15,55],[0,-35,13],85,1600,1100],
}
(HERE/'before_views.json').write_text(json.dumps(views,indent=2),'utf-8')
