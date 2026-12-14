"""Read the bow from a saved .na and compare with the original crest and shell."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
import native_geometry as native


EDGES = np.array([[0,1],[1,3],[3,2],[2,0],[4,5],[5,7],[7,6],[6,4],
                  [0,4],[1,5],[2,6],[3,7]])
TOL = .001


def load(path):
    ship = ET.parse(path).find('ship')
    group = next(g for g in ship.findall('partGroups/group') if g.get('name') == 'Bow bulwark')
    ids = list(map(int, group.get('ids').split(',')))
    parts = {int(e.get('instanceId')): e for e in ship.findall('part')}
    meshes = {i: native.mesh(p)[0] for i, p in parts.items() if p.get('id') == '701'}
    return ids, meshes


def difference(a, b):
    return np.linalg.norm(a - b, axis=-1)


def nearest_points(points, starts, vectors):
    offsets = points[:,None,:] - starts
    u = np.einsum('pni,ni->pn', offsets, vectors) / np.einsum('ni,ni->n', vectors, vectors)
    projected = starts + np.clip(u, 0., 1.)[:,:,None] * vectors
    return difference(points[:,None,:], projected).min(axis=1)


def edge_audit(reference, edges):
    """Probe the real edge and each collinear split point, including interval midpoints."""
    lo = reference.min(axis=0) - .01
    hi = reference.max(axis=0) + .01
    close = edges[(edges.max(axis=1) >= lo).all(axis=1) & (edges.min(axis=1) <= hi).all(axis=1)]
    if not len(close):
        close = edges
    a, b = reference
    delta = b - a
    ends = close.reshape(-1, 3)
    u = (ends - a) @ delta / (delta @ delta)
    near_line = difference(ends, a + u[:,None] * delta) <= .002
    u = np.unique(np.r_[0., np.clip(u[near_line], 0., 1.), 1.])
    probes = np.unique(np.r_[u, (u[1:] + u[:-1]) / 2., np.linspace(0.,1.,51)])
    points = a + probes[:,None]*delta
    errors = nearest_points(points, close[:,0], close[:,1]-close[:,0])
    distant = errors > .01
    if distant.any():
        errors[distant] = nearest_points(points[distant], edges[:,0], edges[:,1]-edges[:,0])
    return float(errors.max())


def solid_record(vertices):
    t = vertices[native.F]
    normal = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
    lengths = np.linalg.norm(normal, axis=1)
    align = (normal[::2]*normal[1::2]).sum(axis=1) / np.maximum(lengths[::2]*lengths[1::2], 1e-100)
    unique = difference(vertices[:,None,:], vertices[None,:,:])[np.triu_indices(8,1)].min()
    return dict(volume_m3=native.volume(vertices,native.F), shortest_distinct_corner_m=float(unique),
                min_native_subface_area_m2=float(lengths.min()/2), least_face_normal_agreement=float(align.min()),
                forward_abcd_normal_z_min=float(normal[:2,2].min()),
                forward_abcd_mean_delta_m=float(vertices[:4,2].mean()-vertices[4:,2].mean()))


def top_surface_distance(edge, vertices):
    """The old centreline is internal to the terminal cap's top quadrilateral."""
    tris = vertices[native.F[8:10]]
    errors = []
    for point in np.linspace(*edge, 101):
        nearest = float('inf')
        for triangle in tris:
            u,v = triangle[1:]-triangle[0]
            bary = np.linalg.lstsq(np.column_stack((u,v)),point-triangle[0],rcond=None)[0]
            if bary.min() >= 0 and bary.sum() <= 1:
                nearest = min(nearest, np.linalg.norm(point-triangle[0]-bary[0]*u-bary[1]*v))
            starts = triangle
            edges = np.roll(triangle,-1,axis=0)-starts
            nearest = min(nearest,nearest_points(point[None,:],starts,edges)[0])
        errors.append(nearest)
    return float(max(errors))


def inspect(candidate, original):
    _, source = load(original)
    ids, meshes = load(candidate)
    missing = [i for i in ids if i not in meshes]
    solids = {i: solid_record(meshes[i]) for i in ids if i in meshes}
    bow_edges = np.concatenate([meshes[i][EDGES] for i in solids if i not in range(1929,1959)])
    records = []
    bends = []
    metadata_file = candidate.parent/'Bow.json'
    layout = json.loads(metadata_file.read_text('utf-8')) if metadata_file.exists() else {}
    has_layout = layout.get('sha256') == hashlib.sha256(candidate.read_bytes()).hexdigest() and 'sections' in layout

    def add(key, side, refid, edge):
        records.append(dict(relationship=key, side=side, reference_part=refid,
                            max_sample_distance_m=edge_audit(edge, bow_edges)))

    for side in (-1,1):
        o = int(side == -1)
        # Original crest is the full outer and inner top edge, including the two aft shoulder cells.
        ids_crest = [1450,1370,*range(1371,1389)] if side == -1 else [1459,1389,*range(1390,1408)]
        for i in ids_crest:
            for column in [o, 1-o]:
                ref = source[i][[column,4+column]]
                if has_layout and i==ids_crest[-1] and column==1-o and layout.get('stem_fill'):
                    error=top_surface_distance(ref, meshes[layout['stem_fill'][-1]])
                    records.append(dict(relationship='original_stem_centreline_on_solid_cap',side=side,
                                        reference_part=i,max_sample_distance_m=error))
                else:
                    add('original_crest', side, i, ref)
        for i in range(1446 if side<0 else 1455,1451 if side<0 else 1460):
            for column in [o,1-o]:
                add('original_aft_return_edge', side, i, source[i][[4+column,6+column]])
        for k in range(19):
            topside = 944+21*k
            deck = topside+1
            # Current lower hull and deck may have new coordinate frames. Read their actual world edges.
            add('underside_to_hull', side, topside, meshes[topside][[o,4+o]])
            add('deck_upper_edge', side, deck, meshes[deck][[o,4+o]])
            add('deck_lower_edge', side, deck, meshes[deck][[2+o,6+o]])

        if has_layout:
            grid=layout['sections'][str(side)]
            def paired(kind, i, a, j, b):
                err=float(difference(meshes[i][a],meshes[j][b]).max())
                records.append(dict(relationship=kind,side=side,reference_part=i,other_part=j,max_sample_distance_m=err))
            for col, tiers in enumerate(grid):
                for k, i in enumerate(tiers):
                    if k:
                        paired('between_horizontal_tiers',tiers[k-1],[0,1,4,5],i,[2,3,6,7])
                    if col:
                        paired('between_adjacent_sections',grid[col-1][k],[0,1,2,3],i,[4,5,6,7])
                if col:
                    rid=(1409 if side>0 else 1408)+2*(col-1)
                    paired('wall_to_upper_root',tiers[0],[2,3,6,7],rid,[0,1,4,5])
                    prior_wall=((1460 if side>0 else 1451) if col==1 else
                                (1389 if side>0 else 1370)+col-1)
                    faces=native.F[6:8] if side>0 else native.F[4:6]
                    upper=next(f for f in faces if {2+o,6+o}<=set(f))
                    lower=next(f for f in faces if {o,4+o}<=set(f))
                    def norm(v):
                        n=np.cross(v[1]-v[0],v[2]-v[0])
                        return n/np.linalg.norm(n)
                    def angle(vs,wall):
                        return float(np.degrees(np.arccos(np.clip(norm(vs[wall][upper])@norm(vs[rid][lower]),-1.,1.))))
                    bends.append(dict(side=side,column=col,root=rid,
                                      original_degrees=angle(source,prior_wall),final_degrees=angle(meshes,tiers[0])))
            p=layout['split_deck'][-1]
            # The shoulder only occupies the outside portion of the deck top.
            paired('aft_to_notched_deck',grid[0][0],[2+o,6+o],p,[o,4+o])
            fills=layout.get('stem_fill',[])
            cap=(0 if side>0 else 1)
            for k,i in enumerate(fills):
                paired('stem_closure_to_wall',grid[-1][k],[1-o,3-o,5-o,7-o],i,[cap,2+cap,4+cap,6+cap])
                if k and side>0:
                    paired('stem_closure_tier_to_tier',fills[k-1],[0,1,4,5],i,[2,3,6,7])

    maxima = {kind: max(row['max_sample_distance_m'] for row in records if row['relationship']==kind)
              for kind in sorted({row['relationship'] for row in records})}
    failures = [i for i, row in solids.items() if any(value <= 0. for value in row.values())]
    return dict(file=candidate.name, sha256=hashlib.sha256(candidate.read_bytes()).hexdigest(),
                original_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                bow_group_solids=len(solids), non_701_in_bow=missing, bad_solid_or_face_ids=failures,
                independent_corner_and_face_checks={k:min(row[k] for row in solids.values()) for k in next(iter(solids.values()))},
                edge_tolerance_m=TOL, max_edge_distance_m=maxima,
                sample_scope='Original crest/return and 19 current shell/deck interfaces on each side. Row, column and terminal cap interfaces use full corresponding 3D corners when the matching construction map is present.',
                root_normal_bends=bends,
                max_root_bend_degrees={v:max(b[v] for b in bends) for v in ['original_degrees','final_degrees']} if bends else None,
                median_root_bend_degrees={v:float(np.median([b[v] for b in bends])) for v in ['original_degrees','final_degrees']} if bends else None,
                checks=records, passed=not (missing or failures) and max(maxima.values())<=TOL)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('original',type=Path)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    result=inspect(args.candidate,args.original)
    if args.out:
        args.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('checks','root_normal_bends')},indent=2))
    sys.exit(0 if result['passed'] else 1)
