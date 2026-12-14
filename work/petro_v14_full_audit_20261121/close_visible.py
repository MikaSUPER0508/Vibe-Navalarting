import copy
import json
import xml.etree.ElementTree as ET

from check_and_snap import (D,SOURCE,TARGET,canon,digest,parse,save,ng,np,cKDTree,
                            write_world,nearby_edges,vertices_701,group_map,local_meshes)
from surface_audit import audit_gaps


FINAL=D/'candidate_final.na'

# A square-cut wall end can share the inboard edge while leaving the exposed
# corner open. Match the retained end to the original sloped wall's cut plane.
WALL_MITRES=[
    (16415,15756,[(2,3),(3,2),(6,7),(7,6)]),
    (16386,15724,[(2,3),(3,2),(6,7),(7,6)]),
    (16385,15719,[(2,1),(3,3),(6,5),(7,7)]),
]
# Each mirrored pair keeps the common reference edge on the shaft cladding.
# Only the four end nodes on the neighboring plate change when they disagree.
SHAFT_SEATS=[
    (4299,4297,4300,4298,[(0,4),(1,5),(2,6),(3,7)]),
    (4317,4313,4318,4314,[(1,4),(5,5),(3,6),(7,7)]),
]


def moves_for_seats(mesh):
    plan={};seats=[]
    for part,ref,pairs in WALL_MITRES:
        new=mesh[part].copy()
        for a,b in pairs:
            new[a]=mesh[ref][b]
        plan[part]=new
        seats.append(dict(moved_part=part,seat=ref,corner_pairs=pairs,kind='upper platform wall miter'))

    # The narrow return here belongs behind a wider wall. Use just the area
    # of the face it actually meets; expanding its full width would cover the
    # nearby opening in the platform.
    part,ref=16253,16252
    new=mesh[part].copy()
    new[[0,1,4,5],2]=mesh[ref][2,2]
    new[[1,5],0]=mesh[ref][3,0]
    plan[part]=new
    seats.append(dict(moved_part=part,seat=ref,corner_pairs=[(1,3),(5,7)],kind='narrow platform wall return'))

    for right,r_ref,left,l_ref,matched in SHAFT_SEATS:
        dist,pmap=cKDTree(mesh[left]).query(mesh[right]*[-1,1,1])
        rdist,rmap=cKDTree(mesh[l_ref]).query(mesh[r_ref]*[-1,1,1])
        assert dist.max()<.00004 and rdist.max()<.00004
        for p,r,correspondence in [(right,r_ref,matched),
                                    (left,l_ref,[(int(pmap[a]),int(rmap[b])) for a,b in matched])]:
            new=mesh[p].copy()
            for a,b in correspondence:
                new[a]=mesh[r][b]
            plan[p]=new
            seats.append(dict(moved_part=p,seat=r,corner_pairs=correspondence,kind='shaft cladding seat'))
    return plan,seats


def quad_quality(a,b):
    va,vb=(ng.volume(p,ng.F) for p in (a,b))
    assert va*vb>0 and .85<vb/va<1.30,(va,vb)
    def normals(p):
        q=p[ng.F]
        return np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])
    na,nb=normals(a),normals(b)
    qa=np.linalg.norm(na,axis=1);qb=np.linalg.norm(nb,axis=1)
    ok=qa>1e-9
    assert np.all((qb[ok]>.44*qa[ok])&(np.sum(na[ok]*nb[ok],axis=1)>0))


def main():
    source=json.loads((D/'snapshot.json').read_text('utf8'))
    snap=json.loads((D/'snap_report.json').read_text('utf8'))
    found=json.loads((D/'surface_joints.json').read_text('utf8'))
    assert digest(TARGET)==snap['candidate_sha256']==found['candidate_sha256']
    r,by=parse(TARGET)
    ids,v=vertices_701(by);mesh=dict(zip(ids,v))
    plan,rows=moves_for_seats(mesh)
    wanted={tuple(sorted([q['moved_part'],q['seat']])) for q in rows}
    assert wanted=={tuple(p['parts']) for p in found['visible_by_sample']}
    for i,v2 in plan.items():
        quad_quality(mesh[i],v2)
        write_world(by[i],v2,mesh[i])
    ET.ElementTree(r).write(FINAL,encoding='utf-8',xml_declaration=True)

    r0,before=parse(SOURCE);r1,after=parse(FINAL)
    actual={i:ng.mesh(after[i])[0] for i in plan}
    assert before.keys()==after.keys()
    modified={i for i in before if canon(before[i])!=canon(after[i])}
    assert modified==set(snap['edited_ids'])|set(plan)
    for i in modified:
        a,b=copy.deepcopy(before[i]),copy.deepcopy(after[i])
        a.find('vertexData').attrib.clear();b.find('vertexData').attrib.clear()
        assert canon(a)==canon(b)
    for q in rows:
        i=q['moved_part'];a=actual[i];ref=mesh[q['seat']]
        displacement=np.linalg.norm(a-mesh[i],axis=1)
        q['maximum_movement_mm']=float(displacement.max()*1000)
        q['maximum_paired_corner_mismatch_mm']=max(float(np.linalg.norm(a[k]-ref[l])*1000) for k,l in q['corner_pairs'])
        assert q['maximum_paired_corner_mismatch_mm']<.001
        quad_quality(mesh[i],a)
    for r in (r0,r1):
        ship=r.find('ship');ship[:]=[e for e in ship if e.tag!='part']
    assert canon(r0)==canon(r1)
    ids,v=vertices_701(after);report=dict(snap)
    report['nearby_edges_more_than_tolerance']=nearby_edges(ids,v)
    geos={i:(v,f) for i,v,f in local_meshes(after)}
    seams=audit_gaps(report,geos,group_map(r1))
    remain=seams['visible_by_sample']
    assert not (wanted & {tuple(s['parts']) for s in remain}),remain
    verification=dict(source_sha256=source['source_sha256'],snapped_sha256=snap['candidate_sha256'],
                      candidate_sha256=digest(FINAL),parts=len(after),updated_parts=len(modified),
                      separately_aligned_end_faces=rows,geometry_count=len(geos),unchanged_6_and_1669=True,
                      visible_scan=seams,in_game_tested=False)
    save('final_seams.json',verification)
    print('final',verification['parts'],len(modified),len(rows),verification['candidate_sha256'])
    print('corrected face end mm',[(q['moved_part'],q['maximum_movement_mm']) for q in rows])
    print('final side-visible',remain)


if __name__=='__main__':
    main()
