from pathlib import Path
import sys
import json

import numpy as np
from shapely.geometry import Point, Polygon

from supervisor_check import parts, tr, polys, ray_hits, w, sha

def check(path, bottom_y):
    records = json.loads((w/'funnels/geometry_final.json').read_text(encoding='utf-8'))
    vents = [int(k) for k,v in records['types'].items() if v.endswith(' hollow vent')]
    assert len(vents)==34
    ship = parts(path)
    targets = {}
    for i,p in ship.items():
        pos = p.find('position')
        if abs(float(pos.get('x')))>20 or abs(float(pos.get('z')))>42 or abs(float(pos.get('y'))-23)>15:
            continue
        m = tr(p)
        if m is None: continue
        faces = m[(m[:,:,1].max(1)>=bottom_y-1e-5)&(m[:,:,1].min(1)<=24)]
        if len(faces): targets[i] = (faces, faces.min(axis=(0,1)),faces.max(axis=(0,1)))
    rows=[]
    for i in vents:
        pipe = tr(ship[i]); top = pipe[:,:,1].max()
        cap = polys(pipe[np.max(abs(pipe[:,:,1]-top),axis=1)<1e-5]);
        assert cap.geom_type=='Polygon' and len(cap.interiors)==1,(i,cap.geom_type)
        bore=Polygon(cap.interiors[0]); c=bore.centroid; mid=np.array(c.coords[0]);
        probes=[mid]
        ring=np.array(bore.exterior.coords)[:-1]
        for fraction in (.4,.75,.95):
            probes.extend(mid+(ring-mid)*fraction)
        xl,zl,xr,zr=bore.bounds; nearby=[(k,m) for k,(m,lo,hi) in targets.items() if hi[0]>xl and lo[0]<xr and hi[2]>zl and lo[2]<zr]
        hits={}
        for k,m in nearby:
            n=0
            for x,z in probes:
                start=float(top)+.001
                d=ray_hits([x,start,z],[0,-1,0],m)
                if np.any((d<start-bottom_y+1e-7)&(d>.0005)): n+=1
            if n: hits[k]=n
        rows.append(dict(id=i,probes=len(probes),minimum_y=bottom_y,top_y=top,blocked_by=hits))
    return dict(sha256=sha(path),count=len(rows),total_probes=sum(q['probes'] for q in rows),rows=rows)

if __name__=='__main__':
    path=Path(sys.argv[1]); record=check(path,float(sys.argv[2]));
    print('pipes',record['count'],'rays',record['total_probes'],'blocked',[(q['id'],q['blocked_by']) for q in record['rows'] if q['blocked_by']]);
    if len(sys.argv)>3: Path(sys.argv[3]).write_text(json.dumps(record,indent=2),'utf-8')
