import json
import xml.etree.ElementTree as ET

import numpy as np

from survey_rebuild import INPUT, USER, OBJ, sha, ng, resolved
from build_rebuild import HERE, OUTPUT, FINAL, ANCHOR_BODY, SHANK, ANCHOR, HULL, WATER, FLOOR, RIM, UPPER
from check_v6 import clearance
from check_v7 import stacks, nearest, summary, sample_edge
from validate import read_geometry_audit, series
from survey_v7 import gauge
from audit_na import compare_na, inspect_na
from mesh_patch import source


def verify():
    plan=json.loads((HERE/'Build.json').read_bytes())
    p,g,m=resolved(FINAL,True);before,g0,_=resolved(INPUT)
    assert sha(USER)==sha(INPUT)==plan['baseline']
    assert sha(FINAL)==plan['final']
    ids={i for stage in plan['added'].values() for _,i in stage}
    geom=read_geometry_audit(p,g,m,ids|set(plan['replaced']))
    structure=inspect_na(FINAL)
    diff=compare_na(INPUT,FINAL,allow_changed=list(map(int,plan['replaced'])),allow_removed=list(map(int,plan['removed'])),
                    max_parts=3000,new_decimals=5)
    assert structure['passed'] and diff['passed'],diff['errors']
    retained=set(before)&set(p)-set(plan['replaced'])
    assert all(ET.tostring(before[i])==ET.tostring(p[i]) for i in retained)
    assert len(g[ANCHOR_BODY])==len(g[SHANK])==len(plan['apertures'])==3
    debug={}
    bare={i:t for i,t in m.items() if i not in g[ANCHOR_BODY] and i not in g[SHANK]}
    for name,config in plan['apertures'].items():
        q=clearance(config,p,g,bare)
        debug[name]=q
        print(name,'bore',[(round(x['radius_m'],4),x['blocked_rays']) for x in q['probes']])
        for ray in q['probes']:
            if ray['blocked_rays']:
                hits=[(x['instance'],x['distances']) for hit in ray['collisions'] for x in hit['hit']]
                print('  ',len(hits),hits[:10])
        body=config['anchor_body'];shank=config['shank'];shaft=config['pipe']['instance']; opening=config['lip']['instance']
        v,f=m[body];w,k=m[shank]
        shank_rear=w[(w-np.array(config['anchor_pin_m']))@np.array(config['axis'])<.24]
        q['anchor_crown']=body;q['anchor_shank']=shank;q['opening_rim']=opening
        q['shank_crown_nearest_m']=float(nearest(shank_rear,v[f]).min())
        q['spare_tube_center_ray_separate_stock']=True
        main_v,_=m[shaft];a,b=np.array(config['pipe']['endpoints_m']);axis=(b-a)/np.linalg.norm(b-a)
        z=(main_v-a)@axis
        q['pipe_cap_center_error_m']=float(max(np.linalg.norm(main_v[z<z.min()+.0001].mean(0)-a),
                                             np.linalg.norm(main_v[z>z.max()-.0001].mean(0)-b)))
        print('  anchor',body,'shank',shank,'crown pin fit mm',round(q['shank_crown_nearest_m']*1000,3))
    joins={}
    for direction,entry in plan['borders'].items():
        z=entry['z'];a=np.asarray(entry['rows']);tag='Bow' if direction=='1' else 'Stern'
        prev=stacks(m,entry['retained']);now=stacks(m,[i for group,i in plan['added'][tag] if group in (HULL,WATER)])
        joins[tag]={}
        for j,side in ((1,'port'),(2,'starboard')):
            points=sample_edge(np.c_[a[:,j],a[:,0],np.full(len(a),z)],.12)
            dist=nearest(points,prev)+nearest(points,now)
            joins[tag][side]=summary(dist)
            joins[tag][side]['worst_xyz']=points[dist.argmax()].round(5).tolist()
    raw_bow,_,raw_stern,_,_=source()
    hull=stacks(m,set(g[HULL])|set(g[WATER]))
    ends={}
    for name,raw,zs in [('Bow',raw_bow,np.linspace(116.01,143.62,207)),('Stern',raw_stern,np.linspace(-138.25,-114.01,184))]:
        data=[]
        for y in (-6.52,-3.24,-1.04,0.,1.54,3.0775,4.28,4.915):
            ref=series(raw,y,zs,1);got=series(hull,y,zs,1)
            valid=np.isfinite(ref)&np.isfinite(got);data.extend(abs(ref[valid]-got[valid]))
        ends[name]=summary(data)
    new701=[i for i in ids if p[i].get('id')=='701']
    geom['new_701_min_volume_m3']=min(ng.volume(*m[i]) for i in new701)
    geom['new_701_min_thickness_m']=min(gauge(*m[i]) for i in new701)
    geom['count_701']=sum(e.get('id')=='701' for e in p.values())
    geom['merged_same_course']=len(plan['details']['merged_cells'])
    print('counts',len(p),len(ids),'geometry',geom['front_failed'],geom['serious_fold'],'joins',joins,'outline',ends)
    outcome=dict(file=FINAL.name,sha=sha(FINAL),input_sha=sha(INPUT),obj_sha=sha(OBJ),valid=True,
       counts={k:[len(g0.get(k,[])),len(v)] for k,v in g.items()},unchanged=len(retained),geometry=geom,joins=joins,
       apertures=debug,outer_shape_x=ends,game_runtime=False)
    (OUTPUT/'Verification.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding='utf8')


if __name__=='__main__':
    verify()
