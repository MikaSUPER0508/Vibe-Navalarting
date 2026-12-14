"""Check the two green bow plates and adjoining final steel shelves in world space."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.path.insert(0,str(WORK))
from assemble import inspect, member, sha, signature
from v24_common import mesh


def point_edge(p,a,b):
    direction=b-a
    t=np.clip((p-a)@direction/(direction@direction),0.,1.)
    return float(np.linalg.norm(p-a-t*direction))


def check(path):
    _,_,parts,groups=inspect(path)
    _,_,original,_=inspect(WORK/'live_V23_e57be156349b.na')
    _,_,branch,_=inspect(HERE/'bow.na')
    source=json.loads((HERE/'bow_manifest.json').read_text(encoding='utf-8'))
    rims=json.loads((WORK/'gun_deck/integration_build.json').read_text(encoding='utf-8'))['rim_ids']
    assert {41006,41007} <= set(rims)
    red=source['protected_red']
    assert all(signature(parts[i])==signature(original[i]) for i in red)
    assert len(source['removed'])==118 and not (set(source['removed'])&parts.keys())
    assert all(signature(parts[i])==signature(branch[i]) for i in range(41000,41006))
    def v(i):
        return mesh(parts[i])[0]
    results=defaultdict(list)
    def pairs(key,i,j,ai,bj):
        distances=np.linalg.norm(v(i)[ai]-v(j)[bj],axis=1)
        results[key].extend(float(x) for x in distances)
    def trace(key,points,i,a,b):
        results[key].extend(point_edge(p,v(i)[a],v(i)[b]) for p in points)
    for i,j,ai,bj in source['direct_vertex_seams']:
        pairs('direct_pairs',i,j,ai,bj)
    for i in (70001,1365):
        pairs('adjacent_upper_shell',i,70000 if i==70001 else 70001,[4,5,6,7],[0,1,2,3])
    for i in (41000,41001):
        for j in range(4,8):
            side=j%2
            trace('green_to_diagonal_1365',[v(i)[j]],1365,side,side+2)
    for i in (11911,11912,11913,11914,11921,11922,11923,11924,11925,11926):
        for p in v(i)[np.abs(v(i)[:,1]-3.0775)<.00002]:
            target=41002 if p[2]<=102.00001 else 41004
            side=int(p[0]>0)
            trace('lower_shell_station_vertices',[p],target,4+side,side)
    for i in (7459,7460):
        for p in v(i)[np.abs(v(i)[:,1]-5.5)<.00001]:
            side=2+int(p[0]>0)
            trace('forward_lower_seam',[p],41005,side+4,side)
    for i in (1399,1400):
        s=1 if i==1400 else -1
        for p in sorted([q for q in v(i) if q[0]*s>9.68],key=lambda q:q[1])[:2]:
            side=2+int(s>0)
            trace('weather_deck_edge',[p],1365,side+4,side)
    for j,rim,prior in ((0,41006,1352),(1,41007,1353)):
        pairs('aft_rim_end_faces',rim,prior,[4,5,6,7],[0,1,2,3])
        pairs('rim_bottom_outer_edge',rim,3,[j,4+j],[2+j,6+j])
        results['taper_at_red_end'].extend(float(np.linalg.norm(p-v(3)[j+2])) for p in v(rim)[:4])
        underlying=v(3)
        # Across the entire span the true roof of red piece #3 supplies the deck.
        # Each outer line is linear between corresponding end stations.
        for z, vertex in ((82.46,4+j),(87.06,j)):
            assert abs(v(rim)[vertex,2]-z) < .00002
        if j==0:
            checks=[4,6]
        else:
            checks=[5,7]
        for i in (803,804):
            candidates=[q for q in v(i) if abs(q[2]-82.46)<.00002 and abs(q[1]-3.0775)<.00002 and (q[0]>0)==bool(j)]
            results['aft_lower_shell_at_red'].extend(float(np.linalg.norm(q-v(40)[4+j])) for q in candidates)
    pairs('aft_ledge_to_shell',3,1349,[6,7],[2,3]);pairs('aft_lower_to_shell',40,1349,[4,5],[0,1])
    assert all(i not in parts for i in (41008,41009,41010,41011))
    assert {41000,41001,41002,41003,41004,41005} <= set(member(groups['1']))
    assert {41006,41007} <= set(member(groups['5']))
    assert all(xs and max(xs)<=.001 for xs in results.values()), {k:max(vv) for k,vv in results.items()}
    return dict(sha256=sha(path), baseline_sha256=sha(WORK/'live_V23_e57be156349b.na'),
                original_green_count=118, green_plates=[41000,41001], lower_shell=[41002,41003,41004,41005],
                protected_red_unchanged=red, final_shelf_edging=[41006,41007], extra_shelf_floor_plates=0,
                checks={k:dict(measurements=len(a),maximum_world_gap_m=max(a)) for k,a in results.items()},
                maximum_world_gap_m=max(max(a) for a in results.values()),
                measurements=sum(len(a) for a in results.values()), tolerance_m=.001, passed=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    result=check(args.candidate)
    args.out.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(result['measurements'],result['maximum_world_gap_m'])
