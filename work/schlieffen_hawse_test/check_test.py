import json
import xml.etree.ElementTree as ET

import numpy as np

from build_test import BASELINE, FINAL, HERE, OUT
from survey_test import BASE, sha, ng, resolved
from build_v7 import ANCHOR, HULL, FLOOR, REFLECT, unit
from check_v6 import clearance
from check_v7 import stacks, nearest, summary, sample_edge
from validate import read_geometry_audit
from audit_na import inspect_na, compare_na


def normal_opening(row, meshes):
    collar=row['lip'];p,q=np.asarray(collar['endpoints_m']);axis=unit(q-p)
    u=unit([0.,0.,1.]-axis*axis[2]);v=np.cross(axis,u)
    vicinity=[]
    for i,item in meshes.items():
        if item is None or i==collar['instance']:
            continue
        verts,faces=item
        if np.any(verts.min(0)>p+1.05) or np.any(verts.max(0)<p-1.05):
            continue
        vicinity.extend(verts[faces])
    t=np.asarray(vicinity);out=[]
    for frac in (0.,.45,.70,.87):
        sectors=np.linspace(0.,2.*np.pi,24,endpoint=False) if frac else (0.,)
        blocked=0
        for theta in sectors:
            start=p-axis*.18+frac*collar['diameter_m']*.45*(np.cos(theta)*u+np.sin(theta)*v)
            hit=ng.ray_hits(start,axis,t)
            blocked+=any(1.e-5<x<=.18 for x in hit)
        out.append(dict(relative_radius=frac,samples=len(sectors),blocked=blocked))
    return out


def checks():
    evidence=json.loads((HERE/'Construction.json').read_bytes())
    assert sha(BASE)==sha(BASELINE)==evidence['baseline_sha256']
    assert sha(FINAL)==evidence['sha256']
    before,g0,m0=resolved(BASELINE);after,g1,m=resolved(FINAL)
    keep=before.keys()&after.keys(); removed=set(evidence['removed']);added={i for group in evidence['added'].values() for i in group}
    assert before.keys()-after.keys()==removed and after.keys()-before.keys()==added
    assert all(ET.tostring(before[i])==ET.tostring(after[i]) for i in keep)
    assert all([i for i in g0[g] if i in keep]==[i for i in g1[g] if i in keep] for g in g0)
    design=inspect_na(FINAL)
    diff=compare_na(BASELINE,FINAL,allow_removed=list(map(int,removed)),max_parts=3000,
                    max_added=len(added),new_decimals=5)
    audit=read_geometry_audit(after,g1,m,added)
    assert design['passed'] and diff['passed'] and not audit['front_failed'] and not audit['nonpositive'] and not audit['serious_fold']
    symmetry=0.
    for a,b in evidence['mirror'].items():
        va,_=m[a];vb,_=m[b]
        error=np.linalg.norm((va*REFLECT)[:,None]-vb[None],axis=2).min(1).max()
        symmetry=max(symmetry,float(error))
    result={}
    for stage,row in evidence['stations'].items():
        check=clearance(row,after,g1,m)
        barrel=stacks(m,[row['pipe']['instance']]); host={}
        for tag,part_group in (('outside',HULL),('deck',FLOOR)):
            fit=row[tag];target=stacks(m,fit['parts'])
            outer=np.asarray(fit['outer']);inner=np.asarray(fit['inner']);
            loop=lambda v: sample_edge(np.r_[v,v[:1]],step=.023)
            shape=stacks(m,[i for i in (set(g1[part_group])|set(g1[ANCHOR])) if i in keep])
            p=loop(outer)
            lo,hi=p.min(0)-.45,p.max(0)+.45
            shape=shape[np.all(shape.max(1)>=lo,axis=1)&np.all(shape.min(1)<=hi,axis=1)]
            distance=nearest(p,shape)
            host[tag]=dict(host_match_m=summary(distance), lining_placement_m=summary(nearest(p,target)),
                pipe_endpoint_vertex_match_m=summary(nearest(inner,barrel)+nearest(inner,target)),
                worst_host_xyz_m=p[distance.argmax()].round(5).tolist())
        check['junctions']=host
        check['visible_circular_aperture']=normal_opening(row,m)
        check['new_panels']={k:len(row[k]['parts']) for k in ('outside','deck')}
        result[stage]=check
        print(stage,'tube',check['part'],'rays',[(round(t['radius_m'],4),t['blocked_rays']) for t in check['probes']],
            'joint',[(k,round(v['host_match_m']['max_m']*1000,2),round(v['pipe_endpoint_vertex_match_m']['max_m']*1000,3),v['worst_host_xyz_m']) for k,v in host.items()])
        print('  visible aperture',[(x['relative_radius'],x['blocked']) for x in check['visible_circular_aperture']],check['new_panels'])
        for probe in check['probes']:
            if probe['blocked_rays']:
                print(' blockers',list(dict.fromkeys(b['instance'] for r in probe['collisions'] for b in r['hit']))[:20])
    report=dict(file=FINAL.name,sha256=sha(FINAL),baseline_sha256=sha(BASELINE),structure=design['passed'],diff=diff['passed'],
        parts=len(after),retained_parts_exact=len(keep),removed=len(removed),added=len(added),anchor_group_before=len(g0[ANCHOR]),anchor_group=len(g1[ANCHOR]),
        mirror_701_m=symmetry,forward_701_failures=audit['front_failed'],channels=result,game_runtime=False)
    (OUT/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print(report['parts'],report['retained_parts_exact'],'mirror',symmetry)


if __name__=='__main__':
    checks()
