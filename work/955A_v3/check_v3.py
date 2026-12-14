from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from build_v3 import HERE, V2, digest, mesh
from check_v2 import F, check_hexes, pump_join, ring_join, shared_701, unity_vertices, volume
from core import Source
from details import Surface
from geometry import geometry, read
from verify import compare_hull


def box(t):
    return np.array([t.min((0,1)),t.max((0,1))])


def combined(geometry, *names):
    return np.concatenate([geometry[n][0] for n in names])


def plane_fit(objects, source, hull):
    planes = objects['Forward dive planes'][0]
    refs = {i:source.whole('Fwd_Plane_'+('Port' if i<0 else 'Starboard')) for i in (-1,1)}
    pocket_metrics = {}
    for side in (-1,1):
        group = planes[side*planes[:,0,0]>0]
        step = Surface(hull,0,side)
        base = box(group)
        source_box = box(refs[side])
        x = group.reshape(-1,3)
        root = x[side*x[:,0] < 6.423]
        assert len(root) and root[:,1].min()>-.001 and root[:,1].max()<.902
        depths = [step.outward(z,y) for z in (68.24,69,70,71.39)
                  for y in (.08,.30,.58,.78)]
        assert all(abs(d-6.421)<.001 for d in depths)
        sides = [step.outward(z,y) for z in (68.24,69,70,71.39) for y in (-.075,.965)]
        assert min(sides) > max(depths)+.26
        key = 'starboard' if side>0 else 'port'
        pocket_metrics[key] = {'root_samples':len(root),
            'pocket_depth_m':[float(min(sides)-max(depths)),float(max(sides)-min(depths))],
            'wing_bounds_max_error_m':float(np.abs(base-source_box).max())}
    return pocket_metrics


def visible_sail(ref, geom, old, hull):
    thin = Surface(ref,0,1)
    sail = Surface(geom,0,1)
    previous = Surface(old,0,1)
    deck = Surface(hull)
    r, a, b = [],[],[]
    for z in np.arange(24.25,45.75,.17):
        ymin = deck.outward(z,0)+.06
        ymax = thin.cut(z)[:,:,0].max()-.018
        for y in np.linspace(ymin,ymax,24):
            x,ynew,yold = [s.outward(z,y) for s in (thin,sail,previous)]
            if all(v is not None for v in (x,ynew,yold)):
                r.append(x)
                a.append(ynew)
                b.append(yold)
    def summarize(x):
        diff = abs(np.asarray(r)-x)
        return {'count':len(diff),'median_m':float(np.median(diff)),
                'p95_m':float(np.percentile(diff,95)),'max_m':float(diff.max())}
    return {'v2':summarize(b),'v3':summarize(a)}


def run():
    build = json.loads((HERE/'Build.json').read_text('utf-8'))
    data = HERE/'955A_V3.na'
    baseline = Path(build['baseline'])
    source_path = Path(build['reference'])
    assert digest(data)==build['candidate_sha256'] and digest(source_path)==build['reference_sha256']
    assert digest(baseline)==build['baseline_sha256']
    parts,groups = read(data)
    prev,old_groups = read(baseline)
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    assert len(parts) == len(ET.parse(data).findall('./ship/part')) <= 2800
    assert set(x.get('id') for x in parts.values()) <= {'0','701','717','1148'}
    assert not {'Masts','Pump-jet static details'}.intersection(groups)
    kept = set(prev)-set(build['removed_ids'])
    assert all(ET.tostring(parts[i])==ET.tostring(prev[i]) for i in kept)
    assert all(parts[i].get('ignorePhysics')=='true' for group in ('Deck lines','Draft marks') for i in groups[group])
    ids = [i for i,p in parts.items() if p.get('id')=='701']
    vertices = np.array([unity_vertices(parts[i]) for i in ids])
    q = vertices[:,F[:2]]
    normals = np.cross(q[:,:,1]-q[:,:,0],q[:,:,2]-q[:,:,0])[:,:,2]
    advance = vertices[:,:4,2].mean(1)-vertices[:,4:,2].mean(1)
    jacobians = check_hexes(vertices)
    assert min(advance)>0 and (normals>0).all()
    assert (jacobians>0).all(), [(i,float(j)) for i,j in zip(ids,jacobians) if j<=0]
    assert all(volume(v,F)>1e-10 for v in vertices)
    assert all(volume(*mesh(p))>0 for p in parts.values() if p.get('id')=='0')
    num, seam = shared_701(parts,HERE/'Planned701.npz')
    new,old = geometry(data),geometry(baseline)
    source = Source(source_path)
    opts = ('Main hull','Round hull','Deck hatches','Bow fairings')
    h = combined(new,'Main hull','Round hull')
    prev_build = json.loads((V2/'Build.json').read_text('utf-8'))
    report = {
        'candidate_sha256':digest(data),'reference_sha256':digest(source_path),
        'baseline_sha256':digest(baseline),'parts_before':len(prev),'parts':len(parts),
        'type_counts':dict(Counter(p.get('id') for p in parts.values())),
        'groups':{g:len(ids) for g,ids in groups.items()},'retained_parts':len(kept),
        'checked_701':len(ids),'checked_paint':len(groups['Draft marks'])+len(groups['Deck lines']),
        'minimum_701_forward_m':float(min(advance)),
        'shared_701_positions':num,'shared_701_max_mm':seam,
        'mixed_hull_seams':ring_join(parts,groups,build['stations_m']),
        'pump_seams':pump_join(parts,groups,prev_build['pump'],np.load(V2/'stock.npz')),
        'forward_planes':plane_fit(new,source,h),
        'visible_sail_width':visible_sail(source.components('Sail_Submerged')[0],new['Sail'][0],
                                          old['Sail'][0],h),
        'hull_radial_surface':{'v2':compare_hull(source_path,combined(old,*opts)),
                               'v3':compare_hull(source_path,combined(new,*opts,'Bow pocket doors'))},
        'game_runtime_test':False,
    }
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),'utf-8')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    run()
