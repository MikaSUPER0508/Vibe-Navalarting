import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw

from build import HERE, OUTPUT, envelope
from native_geometry import mesh, volume
from source_geometry import hull_and_groups, slice_segments


def bounds(triangles):
    low, high = triangles.min(axis=(0,1)), triangles.max(axis=(0,1))
    return {'min_xyz_m': low.tolist(), 'max_xyz_m': high.tolist(), 'extent_xyz_m': (high-low).tolist()}


def profile_joints(triangles, stations):
    comparisons = []
    for z in stations[1:-1]:
        # Extrapolate the two independent runs back to the nominal joint, avoiding exactly coplanar cuts.
        near = .000060
        cuts = [slice_segments(triangles, 2, z + near*i) for i in (-2,-1,1,2)]
        low = max(section[:,:,1].min() for section in cuts)
        high = min(section[:,:,1].max() for section in cuts)
        for y in np.linspace(low+.018, high-.018, 71):
            edge = [envelope(section, y) for section in cuts]
            comparisons.append([z, y, abs((2*edge[1]-edge[0])-(2*edge[2]-edge[3]))])
    return np.array(comparisons)


def audit(path, label):
    hull, _, _ = hull_and_groups()
    ship = ET.parse(path).find('ship')
    parts = ship.findall('part')
    ids = [int(p.get('instanceId')) for p in parts]
    groups = {group.get('name'): list(map(int, group.get('ids').split(','))) for group in ship.findall('partGroups/group')}
    assert 1 <= len(parts) <= 500 and len(ids) == len(set(ids))
    assert all(p.get('id') == '0' for p in parts)
    assert sorted(ids) == sorted(sum(groups.values(), []))
    native = {int(part.get('instanceId')): mesh(part) for part in parts}
    volumes = {i: volume(v,f) for i,(v,f) in native.items()}
    assert min(volumes.values()) > 0
    assert all(np.isfinite(v).all() for v,f in native.values())
    hull_ids = groups['Hull'] + groups['Forecastle']
    final = np.concatenate([native[i][0][native[i][1]] for i in hull_ids])

    all_errors = []
    silhouettes = []
    for z in np.arange(-79.27963, 81.0, .31):
        reference = slice_segments(hull,2,z)
        result = slice_segments(final,2,z)
        if not len(reference) or not len(result):
            continue
        lo = np.array([reference[:,:,1].min(),result[:,:,1].min()])
        hi = np.array([reference[:,:,1].max(),result[:,:,1].max()])
        silhouettes.append((z, *(np.r_[lo[1]-lo[0],hi[1]-hi[0]])))
        for y in np.arange(lo.max()+.06, hi.min()-.055, .18):
            ref_width = envelope(reference,y)
            if ref_width > .007:
                all_errors.append((z,y,envelope(result,y)-ref_width))
    measured = np.asarray(all_errors)
    per_zone = {}
    for name, condition in [('aft',measured[:,0]<-54.747),('mid',(measured[:,0]>=-54.747)&(measured[:,0]<=58.58)),('bow',measured[:,0]>58.58)]:
        selection = measured[condition]
        abs_error = abs(selection[:,2])
        per_zone[name] = {'samples':len(selection),'median_m':float(np.median(abs_error)),
                          'p95_m':float(np.quantile(abs_error,.95)),
                          'max_m_at_z_y_signed_error': selection[np.argmax(abs_error)].tolist()}

    report = {
        'file': path.name, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
        'part_count': len(parts), 'type0_parts': len(parts), 'positive_native_volumes':len(volumes),
        'group_counts': {name:len(members) for name,members in groups.items()},
        'scale':15, 'transform':'(x,y,z) times 15; no offset; +Z bow, +Y up',
        'source_hull_bounds': bounds(hull),'native_hull_bounds':bounds(final),
        'native_hull_and_structures_bounds': bounds(np.concatenate([v[f] for v,f in native.values()])),
        'sampled_absolute_half_breadth_error': per_zone,
        'game_load_checked':False,
    }
    if path.resolve() == OUTPUT.resolve():
        stations = np.loadtxt(HERE / 'stations.txt')
        joints = profile_joints(final, stations)
        report['longitudinal_hull_stations'] = len(stations)
        report['longitudinal_joint_samples'] = {
            'definition': 'Absolute half-breadth differences from opposite sides extrapolated to the station',
            'n':len(joints), 'p95_m':float(np.quantile(joints[:,2],.95)),
            'max_z_y_delta_m':joints[joints[:,2].argmax()].tolist(),
        }
    (HERE / f'{label}_geometry.json').write_text(json.dumps(report,indent=2), encoding='utf-8')
    np.savetxt(HERE / f'{label}_silhouette.tsv', np.asarray(silhouettes), fmt='%.5f', delimiter='\t',
               header='station_z_m\tlower_profile_delta_m\tupper_profile_delta_m')

    stations = [-78.8,-77.0,-74.5,-70.25,-68.0,-65.85,-63.0,-60.0, 60,65,70,75,77.4,78.3,79.4,80.55]
    im = Image.new('RGB',(1280,960),'#f4f7fa')
    draw = ImageDraw.Draw(im)
    for i,z in enumerate(stations):
        left, top = (i%4)*320, (i//4)*240
        draw.text((left+14,top+10),f'Z {z:+.2f} m | OBJ black, native red',fill='#283142')
        def pixels(p):
            return left+24 + 32*p[0], top+125 - 12.8*p[1]
        draw.line([(left+24,top+25),(left+24,top+228)],fill='#b8c4cf')
        draw.line([(left+22,top+125),(left+305,top+125)],fill='#b8c4cf')
        reference = slice_segments(hull,2,z+.0001)
        result = slice_segments(final,2,z+.0001)
        for segments,color,width in ((result,'#d34b44',1),(reference,'#252b31',2)):
            for a,b in segments:
                if min(a[0],b[0]) >= -.003:
                    draw.line([pixels(a),pixels(b)],fill=color,width=width)
    im.save(HERE / f'{label}_sections.png')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    import sys
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else OUTPUT, sys.argv[2] if len(sys.argv)>2 else 'final')
