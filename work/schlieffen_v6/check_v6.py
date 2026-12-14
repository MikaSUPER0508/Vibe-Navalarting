from collections import Counter
import json
import xml.etree.ElementTree as ET

import numpy as np

from study_v6 import INPUT,HERE,FORMER,tagged
from build_v6 import FINAL,SHOULDER,pipe_mesh
from survey import ng,sha
from sections import cut,crossings
from validate import load,read_geometry_audit,series
from rebuild import HULL,WATER,ANCHOR,HAWSE_START,HAWSE_END,HAWSE_BOTTOM,unit
from study_v6 import V5


def resolved(path, anchors=False):
    p,g,m=load(path)
    for i,e in p.items():
        if e.get('id')=='1148':
            m[i]=pipe_mesh(e)
    if anchors:
        from delivery import stock_mesh
        from survey import PROJECT
        cache=np.load(PROJECT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
        for i,e in p.items():
            if m[i] is None:
                m[i]=stock_mesh(e,cache)
    return p,g,m


def armor(g,m,p):
    hull=np.concatenate([m[i][0][m[i][1]] for i in g[HULL]])
    belt=np.concatenate([m[i][0][m[i][1]] for i in g[WATER]])
    all_z=np.r_[hull[:,:,2].ravel(),belt[:,:,2].ravel()]
    result={}
    zs=np.linspace(all_z.min()+.002,all_z.max()-.002,1817)
    for y in (-1.04,-.52,0.,.52,1.04):
        lower=hull if y==-1.04 else belt;upper=hull if y==1.04 else belt
        sample={}
        for side in (-1,1):
            a=series(lower,y-1.e-6,zs,side);b=series(upper,y+1.e-6,zs,side)
            valid=np.isfinite(a)&np.isfinite(b);delta=np.abs(a-b);k=int(np.nanargmax(delta))
            sample[str(side)]=dict(samples=int(valid.sum()),max_mm=float(delta[k]*1000),p95_mm=float(np.nanpercentile(delta,95)*1000),
                    worst_z_m=float(zs[k]),over_1mm=int((delta>.001).sum()))
        result[str(y)]=sample
    return dict(joints=result,belt_parts=len(g[WATER]),armor_values=dict(Counter(p[i].find('armor').get('value') for i in g[WATER])))


def clearance(reg,p,g,m):
    start,end=np.asarray(reg['pipe']['endpoints_m']); i=reg['pipe']['instance']
    a0=np.asarray(reg['mouth']).mean(0); b0=np.asarray(reg['exit']).mean(0)
    axis=unit(end-start); span=np.linalg.norm(end-start)
    n=unit(np.cross(axis,[1,0,0]));t=np.cross(axis,n)
    inner=.45*reg['pipe']['diameter_m']
    tube=m[i][0]; projection=(tube-start)@axis
    radial=np.linalg.norm(tube-start-np.outer(projection,axis),axis=1)
    pre=min(-.025,float((a0-start)@axis)-.10);post=max(span+.025,float((b0-start)@axis)+.18)
    all_mesh={}
    for k,item in m.items():
        if item is None:
            continue
        v,f=item
        a=np.minimum(a0,b0)-1.2;b=np.maximum(a0,b0)+1.2
        if np.any(v.min(0)>b) or np.any(v.max(0)<a):
            continue
        all_mesh[k]=v[f]
    result=[]
    for rad in (0.,.04,.08,inner*.76,inner*.90):
        findings=[]
        for angle in np.linspace(0,2*np.pi,24,endpoint=False) if rad else [0.]:
            q=start+pre*axis+rad*(np.cos(angle)*n+np.sin(angle)*t)
            hit=[]
            for k,v in all_mesh.items():
                cr=ng.ray_hits(q,axis,v)
                inside=[float(x+pre) for x in cr if 1.e-6<x<post-pre]
                if inside:
                    hit.append(dict(instance=k,part=p[k].get('id'),distances=inside))
            if hit:
                findings.append(dict(degrees=math_degrees(angle),hit=hit))
        result.append(dict(radius_m=rad,blocked_rays=len(findings),collisions=findings))
    return dict(part=i,length_m=float(projection.max()-projection.min()),
                inner_diameter_m=float(2*radial.min()),outer_diameter_m=float(2*radial.max()),probes=result)


def rebuilt_seams(g,p,m,plan):
    def mesh(ids):
        return np.concatenate([m[i][0][m[i][1]] for i in ids if p[i].get('id')=='701'])

    bow={i for group,i in plan['added']['Bow'] if group==ANCHOR}
    stern={i for group,i in plan['added']['Stern'] if group==HULL}
    old=mesh(set(g[HULL])-stern); bow_skin=mesh(bow); stern_skin=mesh(stern)
    sections=np.load(V5/'Stations.npz')['stern']
    results={}
    for name,y,length,after in (
        ('bow_lower',HAWSE_BOTTOM,(HAWSE_START,HAWSE_END),bow_skin),
        ('stern_lower',1.54,(sections[0,-1,1,2],sections[0,SHOULDER,1,2]),stern_skin),
    ):
        z=np.linspace(min(length)+.013,max(length)-.013,281)
        results[name]={}
        for side in (-1,1):
            low=series(old,y-.000002,z,side); high=series(after,y+.000002,z,side)
            available=np.isfinite(low)&np.isfinite(high)
            delta=np.abs(high-low)*1000
            results[name][str(side)]={
                'samples':int(available.sum()),'one_sided_samples':int((np.isfinite(low)^np.isfinite(high)).sum()),
                'max_mm':float(np.nanmax(delta)) if available.any() else None,
                'max_at_z_m':float(z[np.nanargmax(delta)]) if available.any() else None,
                'over_1mm':int((delta>1.).sum())}
    return results


def math_degrees(x):
    return float(np.degrees(x))


def run():
    old,og,om=load(INPUT); previous,_,_=load(FORMER)
    p,g,m=resolved(FINAL)
    build=json.loads((HERE/'Build.json').read_text(encoding='utf-8'))
    added={i for u in build['added'].values() for _,i in u}; selected={i for u in build['removed'].values() for i in u}
    same=p.keys()&old.keys(); red={i for i,e in old.items() if tagged(e)}
    changed=[i for i in same if ET.tostring(old[i])!=ET.tostring(p[i])]
    outcome=read_geometry_audit(p,g,m,added)
    outcome.update(input_sha256=sha(INPUT),final_sha256=sha(FINAL),kept=len(same),
         red_count=len(red),red_remaining=sorted(red&p.keys()),changed_existing=changed,
         user_deleted_reappeared=sorted((previous.keys()-old.keys())&p.keys()),additions=len(added),removed=len(selected),
         channels=[dict(stage=area['stage'],side=area['side'],**clearance(area,p,g,m)) for area in build['regions']],
         belt=armor(g,m,p),rebuilt_seams=rebuilt_seams(g,p,m,build),
         chains=sum(e.get('id')=='228' for e in p.values()),game_loaded=False)
    (HERE/'Verification.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:outcome[k] for k in ('parts','kept','red_count','red_remaining','changed_existing','user_deleted_reappeared',
                                 'front_failed','nonpositive','serious_fold','chains')})
    print('nonconvex faces',len(outcome['twisted_new_faces']),'pairs',len(outcome['duplicate_meshes']))
    for a in outcome['channels']:
        print(a['stage'],a['side'],a['part'],a['inner_diameter_m'],[(round(p['radius_m'],3),p['blocked_rays']) for p in a['probes']])
        for q in a['probes']:
            u=Counter((x['instance'],x['part']) for c in q['collisions'] for x in c['hit'])
            if len(u):
                print(' touch',q['radius_m'],u.most_common(7))
    print('Belt max mm', max(r['max_mm'] for sides in outcome['belt']['joints'].values() for r in sides.values()))
    print('Rebuilt seams',outcome['rebuilt_seams'])
    return outcome


if __name__=='__main__':
    run()
