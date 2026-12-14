import numpy as np
import json
from collections import defaultdict
from refit_v18 import (
    BASE, B, BOW_HIGH, BOW_LOW, BOW_Y, D, H, MODEL, N, STERN_Z, T,
    digest, geom, ray_end, section_lines,
)
from validate_v8 import exterior

def shell_meshes(parts,groups):
    use=('Hull Midbody','Deck','Bow Hull','Stern Hull','Anchor Recesses','Deck Edges')
    inds={i for name in use for i in groups[name] if parts[i].get('id') in ('0','701')}
    return {i:geom(parts[i]) for i in inds}

def triangle_set(meshes):
    return np.concatenate([v[f] for v,f in meshes.values()],axis=0)

def report_stats(x):
    x=np.asarray(x)
    return {'samples':len(x),'median_mm':round(float(np.median(x))*1000,5),
            'p95_mm':round(float(np.percentile(x,95))*1000,5),
            'max_mm':round(float(x.max())*1000,5)}

def triangles_in_box(tri,lo,hi):
    return tri[np.all((tri.min(1)<=hi)&(tri.max(1)>=lo),axis=1)]

def intersection_mask(uv, tri, start, stop):
    a=tri[:,0,:2];b=tri[:,1,:2]-a;c=tri[:,2,:2]-a
    det=b[:,0]*c[:,1]-b[:,1]*c[:,0]
    ok=abs(det)>1e-12
    det=np.where(ok,det,1.)
    q=uv[:,None]-a
    u=(q[:,:,0]*c[:,1]-q[:,:,1]*c[:,0])/det
    v=(b[:,0]*q[:,:,1]-b[:,1]*q[:,:,0])/det
    t=(tri[:,0,2]+u*(tri[:,1,2]-tri[:,0,2])+v*(tri[:,2,2]-tri[:,0,2]))
    return ((u>=-1e-8)&(v>=-1e-8)&(u+v<=1.+1e-8)&ok&(t>=start)&(t<=stop)).any(1)

def duct_checks(parts,report,meshes,groups):
    all_used={i:geom(p) for i,p in parts.items()}
    anchors=set(groups['Bow Anchors'])
    checked={}
    for label,entry in report['ducts'].items():
        frame=H.make_frame(entry['origin'],entry['axis'])
        radius=entry['outer_radius']
        collars=entry['collars']
        cap=float(entry['max_end'])
        start=float(entry['min_end'])
        check_r=.85*.9*radius
        states=np.linspace(-check_r,check_r,23)
        uv=np.array(np.meshgrid(states,states)).reshape(2,-1).T
        uv=uv[np.linalg.norm(uv,axis=1)<=check_r]
        lips=[H.local(np.array(c['surface_rim']),frame) for c in collars]
        low=lips[0][:,2].min()-.025
        high=lips[1][:,2].max()+.025
        quiet=np.zeros(len(uv),bool);stowed=quiet.copy()
        for i,(v,f) in all_used.items():
            w=H.local(v,frame)
            if np.any(w.max(0)<[-check_r,-check_r,low]) or np.any(w.min(0)>[check_r,check_r,high]):
                continue
            hit=intersection_mask(uv,w[f],low,high)
            if i in anchors:stowed|=hit
            else:quiet|=hit
        errors=[]
        pipe_v,pipe_f=all_used[entry['id']]
        assert parts[entry['id']].get('id')=='1148'
        hull_panels=np.concatenate([meshes[i][0][meshes[i][1]]
                                    for i in report['bow_panels']+report['stern_panels']])
        for end in collars:
            fitted=np.array(end['pipe_inner_rim'])
            outline=np.array(end['surface_rim'])
            vertices=[all_used[i] for i in end['parts']]
            collared=np.concatenate([v[f] for v,f in vertices])
            for name,ring,body in [('outer',outline,hull_panels),('inner',fitted,pipe_v[pipe_f])]:
                probe=np.concatenate([ring+(np.roll(ring,-1,axis=0)-ring)*t for t in (0,.25,.5,.75)])
                body=triangles_in_box(body,probe.min(0)-.05,probe.max(0)+.05)
                e1=H.distance(probe,collared)
                e2=H.distance(probe,body)
                errors.append((name,report_stats(np.maximum(e1,e2))))
        checked[label]={'pipe_id':entry['id'],'body_length_m':round(cap-start,6),
                        'bore_diameter_at_refit_tube_m':round(radius*1.8,6),
                        'axial_sample_count':len(uv),'blocked_by_ship_or_liner':int(quiet.sum()),
                        'clear_with_stowed_anchor':int((~(quiet|stowed)).sum()),
                        'junctions':errors}
        assert not quiet.any(),(label,'blocked by shell and liner')
        assert all(s['max_mm']<=1 for _,s in errors),(label,'collar seam',errors)
    return checked

def seam_checks(parts, report, shell, input_shell):
    joined=triangle_set(shell)
    tests={}
    for z,name,xlimit in ((BOW_LOW,'bow_deck_aft',4.10),
                          (STERN_Z,'stern_deck',5.50)):
        candidates=triangles_in_box(joined,[-8,2.5,z-.01],[8,6.8,z+.01])[:,:,[1,0,2]]
        x=np.linspace(-xlimit,xlimit,601)
        a=exterior(np.c_[x,np.full_like(x,z-.000075)],candidates,1)
        b=exterior(np.c_[x,np.full_like(x,z+.000075)],candidates,1)
        finite=np.isfinite(a)&np.isfinite(b)
        tests[name]=report_stats(abs(a[finite]-b[finite]))
        tests[name]['both_sides_found']=int(finite.sum())
    for e in report['screen_joins']['seating']:
        points=np.array(e['crest'])[:4]
        pts=np.vstack([points[:-1]+(points[1:]-points[:-1])*w for w in np.linspace(.003,.997,31)])
        values=[]
        for group in ('wall_ids','fascia_ids'):
            tri=np.concatenate([v[f] for v,f in (geom(parts[i]) for i in e[group])])
            values.append(H.distance(pts,tri))
        tests['screen_fascia_'+str(e['side'])]=report_stats(np.maximum(*values))
    return tests

def select_sample(tri,n=5500):
    weights=np.linalg.norm(B.normal(tri),axis=1)
    picks=np.searchsorted(np.cumsum(weights)/weights.sum(),(np.arange(n)+.5)/n)
    random=np.random.default_rng(18)
    uv=random.random((n,2));uv=np.where(uv.sum(1)[:,None]>1.,1.-uv,uv)
    t=tri[picks]
    return t[:,0]+uv[:,0,None]*(t[:,1]-t[:,0])+uv[:,1,None]*(t[:,2]-t[:,0])

def compare_source(shell,old):
    after=triangle_set(shell);before=triangle_set(old)
    result={}
    for name,lo,hi in [('bow',[-4.,3.65,58.63],[4.,6.2,63.05]),
                       ('stern',[-6.0,-3.3,-67.36],[6.0,3.73,-56.2])]:
        tr=triangles_in_box(T,lo,hi)
        pts=select_sample(tr)
        pts=pts[np.all((pts>=lo)&(pts<=hi),axis=1)]
        b=H.distance(pts,triangles_in_box(before,np.array(lo)-.65,np.array(hi)+.65))
        a=H.distance(pts,triangles_in_box(after,np.array(lo)-.65,np.array(hi)+.65))
        result[name]={'V17':report_stats(b),'V18':report_stats(a)}
    return result

if __name__=='__main__':
    report=json.loads((D/'Verification.json').read_text(encoding='utf8'))
    assert digest(MODEL)==report['output_sha256']
    _,p,g=H.read(MODEL)
    _,bp,bg=H.read(BASE)
    m=shell_meshes(p,g)
    bm=shell_meshes(bp,bg)
    report['bore_checks']=duct_checks(p,report,m,g)
    report['joint_readback']=seam_checks(p,report,m,bm)
    report['obj_surface_distance']=compare_source(m,bm)
    for k in ('bore_checks','joint_readback','obj_surface_distance'):print(k,json.dumps(report[k],ensure_ascii=False),flush=True)
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')

