from pathlib import Path
import json, sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
from topology import top_quad

root=ET.parse(HERE/'input/original.na')
parts={int(p.get('instanceId')):p for p in root.findall('./ship/part')}
rows=json.loads((HERE/'parts.json').read_text('utf-8'))
byid={r['instanceId']:r for r in rows}
edges=[(0,1),(0,2),(1,3),(2,3),(4,5),(4,6),(5,7),(6,7),(0,4),(1,5),(2,6),(3,7)]
measures=[]
for low in range(3819,3827):
    p=parts[low]; cap=parts[low+8]; b=top_quad(p); v,f=ng.mesh(cap)
    ends=np.array(b['ends'])[:,[0,2]]
    tang=ends[1]-ends[0];tang/=np.linalg.norm(tang)
    norm=np.array([-tang[1],tang[0]])
    vals=[]
    for i,j in edges:
        if abs(v[i,1]-v[j,1])>.1:
            if v[i,1]>v[j,1]:i,j=j,i
            d=v[j]-v[i]
            vals.append([d[1],abs(d[[0,2]]@norm)])
    m=np.mean(vals,axis=0)
    measures.append(m.tolist())
    print('REFERENCE',low,'rise/offset',m.tolist(),'vertices',np.round(v,6).tolist())

report=dict(reference_ids=list(range(3819,3835)),rise=float(np.median(np.array(measures)[:,0])),
    outward_offset=float(np.median(np.array(measures)[:,1])),details=measures,
    deck_thickness=0.156,deck_color='68747D',deck_reference_ids=list(range(2929,2935))+list(range(2962,2973)))
(HERE/'reference_measurements.json').write_text(json.dumps(report,indent=2),'utf-8')
print('PARAMETERS',report)

topology=json.loads((HERE/'topology_FF0000.json').read_text('utf-8'))
orientation=[]
for ch in topology['chains']:
    selected=[]
    base=np.mean([topology['items'][i]['ybase'] for i,_,_ in ch['path']])
    for r in rows:
        if 'bounds' not in r or r['color'].get('hex') in ('FF0000','FFFF00'):continue
        lo,hi=np.array(r['bounds'])
        if base-.3<hi[1]<base+.5 and lo[1]<base+.3 and hi[1]-lo[1]<3:
            v,f=ng.mesh(parts[r['instanceId']])
            poly=Polygon(v[:,[0,2]]).convex_hull
            if poly.area>.01:selected.append(poly)
    support=unary_union(selected)
    evidence=[]
    for idx,a,b in ch['path']:
        item=topology['items'][idx]; ends=np.array(item['ends'])[:,[0,2]]
        t=ends[b]-ends[a];t/=np.linalg.norm(t)
        normal=np.array([t[1],-t[0]])*(1 if ch['signed_area']>0 else -1)
        center=ends.mean(0)
        inn=center-normal*.25;out=center+normal*.25
        evidence.append(dict(pid=item['pid'],inside=support.covers(Point(inn)),outside=support.covers(Point(out)),normal=normal.tolist()))
    score=sum(int(e['inside'])-int(e['outside']) for e in evidence)
    row=dict(chain=ch['index'],signed_area=ch['signed_area'],score=score,evidence=evidence)
    orientation.append(row)
    print('ORIENTATION',ch['index'],'score',score,'evidence',[(e['pid'],e['inside'],e['outside']) for e in evidence])
(HERE/'orientation.json').write_text(json.dumps(orientation,indent=2),'utf-8')
