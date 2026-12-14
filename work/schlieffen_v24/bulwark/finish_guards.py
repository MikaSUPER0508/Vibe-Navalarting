"""Finish the aft hatch and the flat closures mating to the native searchlight shrouds."""
import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from assemble import inspect, sha, signature
from v24_common import mesh, PRE, volume

HATCH = tuple(range(42213,42221))
CHEEKS = (43159,43161,43168,43170,43323,43325,43332,43334)
SOURCE = HERE.parent/'assembly_preview.na'
GAUGE = json.loads((HERE/'report.json').read_text(encoding='utf-8'))['gauge_m']


def hatch_rings(parts):
    # On the two long plates the inner/outer cuts retain the exact longitudinal
    # stations. Mirror-average the saved opening to reconcile its 0.75 mm offsets.
    def planar_points(i):
        return np.unique(mesh(parts[i])[0][:,[0,2]],axis=0)
    left = planar_points(42213)
    right = planar_points(42217)
    side_x = (right[:,0].min()-left[:,0].max())/2
    side = left[np.isclose(left[:,0],left[:,0].max()),1]
    z_front, z_back = side.max(), side.min()
    fore = planar_points(42219)
    aft = planar_points(42215)
    near_fore, near_aft = fore[:,1].min(), aft[:,1].max()
    x_front = max(fore[np.isclose(fore[:,1],near_fore),0])
    x_back = max(aft[np.isclose(aft[:,1],near_aft),0])
    inside = np.array([[-side_x,z_front],[-side_x,z_back],[-x_back,near_aft],
       [x_back,near_aft],[side_x,z_back],[side_x,z_front],[x_front,near_fore],[-x_front,near_fore]])
    shape = Polygon(inside)
    assert shape.exterior.is_ccw and shape.is_valid
    edges = np.roll(inside,-1,axis=0)-inside
    edges /= np.linalg.norm(edges,axis=1)[:, None]
    normals = edges[:,[1,0]]*[1.,-1.]
    previous = np.roll(normals,1,axis=0)
    outside = inside + GAUGE*(previous+normals)/(1.+np.sum(previous*normals,axis=1))[:,None]
    return inside,outside,normals


def assign(part,world):
    assert all(float(part.find('rotation').get(k))==0 and float(part.find('scale').get(k))==1 for k in 'xyz')
    pivot = np.array([float(part.find('position').get(k)) for k in 'xyz'])
    for prefix,row in zip(PRE,world-pivot):
        for k,value in zip('xyz',row):
            part.find('vertexData').set(prefix+k,format(value,'.12f').rstrip('0').rstrip('.') or '0')


def patch(source, output):
    tree,_,parts,_ = inspect(source)
    inside,outside,_ = hatch_rings(parts)
    for k,i in enumerate(HATCH):
        v = mesh(parts[i])[0].copy()
        corners = np.array([inside[k],inside[(k+1)%8],outside[k],outside[(k+1)%8]])
        footprint = v[:,[0,2]]
        # Match each old pair to its nearest new corner, retaining all native faces.
        nearest = np.linalg.norm(footprint[:,None]-corners[None],axis=2).argmin(1)
        assert sorted(np.bincount(nearest)) == [2,2,2,2], i
        v[:,[0,2]] = corners[nearest]
        assign(parts[i],v)
    for i in CHEEKS:
        v = mesh(parts[i])[0].copy()
        neighbor = mesh(parts[i+1])[0]
        side = np.sign(v[:,0].mean())
        # The short guard supplies the two final parallel sheet planes.
        old_z = v[:,2].copy()
        v[:,2] = np.where(old_z>old_z.mean(),neighbor[:,2].max(),neighbor[:,2].min())
        at_joint = np.isclose(v[:,0]*side,(v[:,0]*side).max())
        v[at_joint,0] = side*(neighbor[:,0]*side).min()
        assign(parts[i],v)
    ET.indent(tree,space='  ')
    tree.write(output,encoding='utf-8',xml_declaration=True)
    return output


def verify(path):
    _,_,base,_ = inspect(SOURCE)
    _,_,parts,_ = inspect(path)
    inner,outer,normals = hatch_rings(base)
    def prism(v):
        return MultiPoint(v[:,[0,2]]).convex_hull
    gaps,thick,heights = [],[],[]
    hparts = {i:mesh(parts[i])[0] for i in HATCH}
    for k,i in enumerate(HATCH):
        v = hparts[i]
        old = mesh(base[i])[0]
        assert np.allclose(old[:,1],v[:,1],atol=1.e-10,rtol=0)
        mid = (inner[k]+inner[(k+1)%8])/2
        signed = (v[:,[0,2]]-mid)@normals[k]
        assert np.count_nonzero(abs(signed)<1.e-9)==4 and np.count_nonzero(abs(signed-GAUGE)<1.e-9)==4
        thick.append(float(signed.max()-signed.min()))
        neighbor = hparts[HATCH[(k+1)%8]]
        for y in (v[:,1].min(),v[:,1].max()):
            for x,z in (inner[(k+1)%8],outer[(k+1)%8]):
                corner=np.array([x,y,z]); a=v[np.linalg.norm(v-corner,axis=1).argmin()]
                b=neighbor[np.linalg.norm(neighbor-corner,axis=1).argmin()]
                assert np.linalg.norm(a-corner)<1.e-8 and np.linalg.norm(b-corner)<1.e-8
                gaps.append(float(np.linalg.norm(a-b)))
        heights.append(float(np.ptp(v[:,1])))
    assert all(float(parts[i].find('position').get('x'))==0 for i in (42215,42219))
    hatch_wall = unary_union([prism(v) for v in hparts.values()])
    cover = unary_union([prism(mesh(parts[i])[0]) for i in (42221,42222,42223)])
    assert all(signature(base[i])==signature(parts[i]) for i in (42221,42222,42223))
    clear = hatch_wall.distance(cover)
    assert Polygon(inner).covers(cover) and clear>.02 and hatch_wall.intersection(cover).area<1.e-10
    evidence = {}
    for i in CHEEKS:
        v = mesh(parts[i])[0]; neighbor = mesh(parts[i+1])[0]; old = mesh(base[i])[0]
        assert np.allclose(v[:,1],old[:,1],rtol=0,atol=1.e-10)
        gauge = float(np.ptp(v[:,2])); assert abs(gauge-GAUGE)<1.e-8
        side = np.sign(v[:,0].mean()); joint_x=side*(neighbor[:,0]*side).min()
        joint = v[np.isclose(v[:,0],joint_x)]; next_face=neighbor[np.isclose(neighbor[:,0],joint_x)]
        assert len(joint)==len(next_face)==4
        # The shorter panel terminates partway up the tall sheet. Test both
        # ends of both shared vertical edges against the real, longer edges.
        error = []
        for q in next_face:
            edge = joint[np.isclose(joint[:,2],q[2])]
            assert len(edge)==2
            a,b=edge; t=np.clip(np.dot(q-a,b-a)/np.dot(b-a,b-a),0,1)
            error.append(float(np.linalg.norm(q-a-t*(b-a))))
        assert max(error)<1.e-8 and prism(v).intersection(prism(neighbor)).area<1.e-10
        evidence[i] = dict(mate=i+1, gauge_m=gauge, vertical_join_max_m=max(error),
                           prior_sheet_gauge_m=float(np.ptp(old[:,2])))
    for i in (*HATCH,*CHEEKS):
        v,f=mesh(parts[i]); t=v[f[:2]]; normal=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]).sum(0)
        assert normal[2]>0 and v[:4,2].mean()>v[4:,2].mean() and volume(v,f)>0
    return dict(sha256=sha(path), source_sha256=sha(SOURCE), target_gauge_m=GAUGE,
                hatch_ids=HATCH, wall_thickness_m=thick, hatch_joint_checks=len(gaps),
                hatch_joint_max_m=max(gaps), hatch_heights_m=heights, cover_clearance_m=clear,
                clear_opening_area_m2=Polygon(inner).area, searchlight_closure_plates=evidence,
                passed=True, game_load_verified=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--save',type=Path)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    final=patch(args.source,args.save) if args.save else args.source
    result=verify(final)
    args.report.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(len(result['hatch_ids']),len(result['searchlight_closure_plates']),result['hatch_joint_max_m'],result['cover_clearance_m'])
