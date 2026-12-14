from pathlib import Path
import hashlib
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import LineString,MultiLineString
from shapely import get_coordinates
from shapely.ops import polygonize, unary_union

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
ROOT = WORK.parents[1]
sys.path[:0] = [str(WORK), str(ROOT/'work/schlieffen_v4')]
from supervisor_bow import inspect_bow, cut
from supervisor_parts import inspect_file
from supervisor_check import mesh, tr

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def index(ship):
    return {int(part.get('instanceId')):part for part in ship.findall('part')}

def read_ids(path):
    return {i for i, role in json.loads(path.read_text(encoding='utf-8'))['added']}

def attributes(node):
    return (node.tag, sorted(node.attrib.items()), list(map(attributes, node)))

def slice_xy(triangles, z):
    lines = cut(triangles, 2, z)
    if not len(lines):
        return None
    xy = lines[:, :, :2].copy()
    endpoints = xy.reshape(-1,2).copy()
    for j, point in enumerate(endpoints):
        matching = np.flatnonzero(np.linalg.norm(endpoints[:j]-point,axis=1)<1e-8)
        if len(matching):
            endpoints[j] = endpoints[matching[0]]
    xy = endpoints.reshape(-1,2,2)
    segments = [line for line in xy if np.linalg.norm(line[0]-line[1])>1e-7]
    if not segments:
        return None
    polygons = list(polygonize(MultiLineString(segments)))
    if not polygons:
        raise ValueError(('Could not close actual triangle slice', z, np.array(segments).tolist()))
    return unary_union(polygons)

def check_overlap(ship, added):
    solids = {}
    for i, p in index(ship).items():
        if p.get('id') not in ('0','701'):
            continue
        xyz, faces = mesh(p)
        lo, hi = xyz.min(axis=0), xyz.max(axis=0)
        if hi[2]<87.06 or lo[2]>102 or hi[1]<=3.07749 or lo[1]>7.7464:
            continue
        solids[i] = (xyz[faces],lo,hi)
    stations = sorted(set(round(float(z),6) for t,_,_ in solids.values() for z in t[:,:,2].ravel() if 87.06<=z<=102))
    depths, sample_count = [],0
    max_cross_overlap = (0,0)
    max_internal_overlap = (0,0)
    max_pair = (0,0,0,0)
    max_vertical = (0,0,0)
    for a,b in zip(stations,stations[1:]):
        if b-a<.00005:
            continue
        for frac in (.15,.5,.85):
            z=a+(b-a)*frac
            shapes = {i:slice_xy(t,z) for i,(t,lo,hi) in solids.items() if lo[2]<z<hi[2]}
            shapes = {i:s for i,s in shapes.items() if s is not None}
            local = [s for i,s in shapes.items() if i in added]
            existing = [s for i,s in shapes.items() if i not in added]
            if not local:
                continue
            sample_count += 1
            new = unary_union(local)
            if existing:
                inter = new.intersection(unary_union(existing))
                max_cross_overlap = max(max_cross_overlap, (inter.area,z))
                if inter.area > 1e-10:
                    xs = np.unique(get_coordinates(inter)[:,0])
                    for x in np.r_[xs,(xs[1:]+xs[:-1])/2]:
                        length = inter.intersection(LineString([(x,2),(x,9)])).length
                        max_vertical = max(max_vertical,(length,z,x))
                if inter.area>1e-6:
                    for i,s in shapes.items():
                        if i not in added:
                            max_pair = max(max_pair, (s.intersection(new).area, i, z, inter.area))
            max_internal_overlap = max(max_internal_overlap,(sum(s.area for s in local)-new.area,z))
    return dict(longitudinal_samples=sample_count,old_new_overlap_max_m2_and_z=max_cross_overlap,
                old_new_max_vertical_intersection_m_z_x=max_vertical,
                new_new_overlap_max_m2_and_z=max_internal_overlap,largest_single_old_intersection_and_z=max_pair)

source_path=ROOT/'outputs/Schlieffen_V23_4410.na'
hull_path=WORK/'hull/candidate.na'
source=ET.parse(source_path)
ship=source.find('ship')
original=index(ship)
hull=ET.parse(hull_path).find('ship')
hp=index(hull)
old_ids=read_ids(WORK/'bow_backup/rows.json')
new_ids=read_ids(WORK/'hull/rows.json')
assert len(old_ids)==68 and len(new_ids)==166
assert not new_ids.intersection(original)
for i in old_ids:
    ship.remove(original[i])
for i in (1359,11923):
    assert attributes(original[i])==attributes(hp[i])
group_box=ship.find('partGroups')
at=list(ship).index(group_box)
for j,i in enumerate(sorted(new_ids)):
    ship.insert(at+j,hp[i])
for group in ship.findall('partGroups/group'):
    members = list(map(int,group.get('ids').split(',')))
    if old_ids.intersection(members):
        assert old_ids.issubset(members)
        members = [i for i in members if i not in old_ids] + sorted(new_ids)
        group.set('ids',','.join(map(str,members)))
        assert int(group.get('primary')) in members
out=HERE/'branch.na'
ET.indent(source,space='  ')
out.write_bytes(ET.tostring(source.getroot(),encoding='utf-8').replace(b'\n',b'\r\n')+b'\r\n')
delivered=ET.parse(out).find('ship')
ps=index(delivered)
assert len(ps)==4508 and len(delivered.findall('part'))==len(ps)
assert all(attributes(p)==attributes(original[i]) for i,p in ps.items() if i not in new_ids)
shape=inspect_bow(out)
report=dict(source_sha256=sha(source_path),branch_sha256=sha(out),net_parts=len(new_ids)-len(old_ids),
            removed=sorted(old_ids),added=sorted(new_ids),changed_existing_parts=[],
            new_hull_shape=shape,old_hull_shape=inspect_bow(source_path),
            assembly=inspect_file(out),overlap_check=check_overlap(delivered,new_ids))
(HERE/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
print(json.dumps(dict(sha256=sha(out),parts=len(ps),shape=shape['upper_v21_crease'],overlap=report['overlap_check']),indent=2))

