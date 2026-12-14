"""Verify the real mesh at both bearing interfaces and along each vent aperture."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

here = Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from supervisor_check import parts, polys, tr


def cap(mesh,y):
    return polys(mesh[np.max(np.abs(mesh[:,:,1]-y),axis=1)<1e-6])


def clip_y(poly,at,dir):
    points=[]
    for j,b in enumerate(poly):
        a=poly[j-1]
        before=(a[1]-at)*dir>=0
        after=(b[1]-at)*dir>=0
        if before!=after:
            points.append(a+(b-a)*((at-a[1])/(b[1]-a[1])))
        if after:
            points.append(b)
    return points


def verify(filename,stage):
    plan=json.loads((stage/'construction.json').read_text(encoding='utf-8'))
    table=parts(filename)
    supports={int(k):v for k,v in json.loads((here/'funnels/geometry_final.json').read_text(encoding='utf-8'))['support_ids'].items()}
    stacks={}
    for name,meta in plan['stacks'].items():
        plate_ids=meta['plate']
        assert not set(plate_ids).intersection(supports.values())
        plate=np.concatenate([tr(table[i]) for i in plate_ids])
        bearing=cap(plate,plan['plate_top'])
        underside=cap(plate,plan['plate_bottom'])
        wall_top=unary_union([cap(tr(table[i]),plan['plate_bottom']) for i in meta['relocated_shoulders']])
        wall_foot=unary_union([cap(tr(table[i]),plan['plate_top']) for i in meta['upper_transition']])
        wall_cover=[underside.intersection(wall_top).area/wall_top.area,bearing.intersection(wall_foot).area/wall_foot.area]
        assert min(wall_cover)>.995,wall_cover
        rows={}
        # Project every actual face crossing the depth interval after clipping in Y.
        # Each pipe is tested against the full assembly, including the original stock wall.
        all_tri=[]
        ventpoints=[tr(table[i]).reshape(-1,3).mean(0) for i in meta['vents']]
        zlo,zhi=min(q[2] for q in ventpoints)-1.1,max(q[2] for q in ventpoints)+1.1
        ylo,yhi=22.95,23.684
        for i,p in table.items():
            pos=p.find('position')
            if abs(float(pos.get('y'))-23)>12 or not zlo-16<float(pos.get('z'))<zhi+16:
                continue
            m=tr(p)
            if m is None:
                continue
            mask=(m[:,:,1].max(1)>=ylo)&(m[:,:,1].min(1)<=yhi)&(m[:,:,2].max(1)>zlo)&(m[:,:,2].min(1)<zhi)
            if np.any(mask):
                all_tri.append(m[mask])
        triangles=np.concatenate(all_tri)
        for i in meta['vents']:
            pipe=tr(table[i])
            ring=tr(table[supports[i]])
            foot=cap(pipe,pipe[:,:,1].min())
            crest=cap(ring,ring[:,:,1].max())
            footring=cap(ring,ring[:,:,1].min())
            gap_upper=abs(float(pipe[:,:,1].min()-ring[:,:,1].max()))
            gap_lower=abs(float(ring[:,:,1].min()-plan['plate_top']))
            contact_upper=foot.intersection(crest).area/foot.area
            contact_lower=footring.intersection(bearing).area/footring.area
            hole=Polygon(foot.interiors[0]).buffer(-2e-6)
            x0,z0,x1,z1=hole.bounds
            mask=(triangles[:,:,0].max(1)>=x0)&(triangles[:,:,0].min(1)<=x1)&(triangles[:,:,2].max(1)>=z0)&(triangles[:,:,2].min(1)<=z1)
            occupied=[]
            for t in triangles[mask]:
                q=clip_y(clip_y(t,ylo,1),yhi,-1)
                if len(q)>=3:
                    poly=Polygon(np.array(q)[:,[0,2]])
                    if poly.area>1e-14 and poly.intersects(hole):
                        occupied.append(poly.intersection(hole))
            blocked=unary_union(occupied).area
            rows[i]=dict(pipe_ring_bearing_ratio=contact_upper,ring_shelf_bearing_ratio=contact_lower,upper_gap_m=gap_upper,lower_gap_m=gap_lower,blocked_aperture_m2=blocked)
        stacks[name]=dict(pipe_count=len(rows),wall_bearing_ratios=wall_cover,aperture_height_interval_m=[ylo,yhi],parts=rows)
        print(name,'minimum pipe and ring contacts',min(r['pipe_ring_bearing_ratio'] for r in rows.values()),min(r['ring_shelf_bearing_ratio'] for r in rows.values()),'max blocked area',max(r['blocked_aperture_m2'] for r in rows.values()),flush=True)
    result=dict(sha256=hashlib.sha256(filename.read_bytes()).hexdigest(),stacks=stacks)
    for stack in stacks.values():
        for i,r in stack['parts'].items():
            assert min(r['pipe_ring_bearing_ratio'],r['ring_shelf_bearing_ratio'])>.65,(i,r)
            assert max(r['lower_gap_m'],r['upper_gap_m'])<.001 and r['blocked_aperture_m2']<1e-8,(i,r)
    return result


if __name__=='__main__':
    directory=here/'shelf_fit'
    filename=Path(sys.argv[1]) if len(sys.argv)>1 else directory/'branch.na'
    result=verify(filename,directory)
    (directory/('report.json' if filename.parent==directory else 'delivery_check.json')).write_text(json.dumps(result,indent=2),'utf-8')
