from collections import Counter
import json
import sys

import numpy as np

from build_v7 import (PART_LIMIT, HULL, RIM, FLOOR, DECK, WATER, ANCHOR, UPPER, Z0, Z1, AFT,
                      REFLECT, HAWSE_BOTTOM, axis_normals)
from survey_v7 import HERE, INPUT, OBJ, gauge, ng, sha
from sections import cut, crossings
from mesh_patch import source, polygons, triangles
from check_v6 import clearance, resolved, armor
from validate import read_geometry_audit, series
from audit_na import inspect_na, compare_na


def summary(values):
    v=np.asarray(values,dtype=float)
    valid=v[np.isfinite(v)]
    if not len(valid):
        return dict(n=0, median_m=None,max_m=None,over_1mm=None)
    return dict(n=len(valid), median_m=float(np.median(valid)), max_m=float(valid.max()),
                over_1mm=int((valid>.001).sum()))


def nearest(points, tris, chunk=28):
    """Exact distance to bounded actual triangles, including their edges."""
    t=np.asarray(tris); a,b,c=t[:,0],t[:,1],t[:,2]
    u,v=b-a,c-a
    uu=np.einsum('ij,ij->i',u,u);uv=np.einsum('ij,ij->i',u,v);vv=np.einsum('ij,ij->i',v,v)
    ns=np.cross(u,v);norm=np.linalg.norm(ns,axis=1);norm2=uu*vv-uv*uv
    seg=np.roll(t,-1,axis=1)-t;length=np.maximum(1.e-16,np.einsum('tij,tij->ti',seg,seg))
    result=[]
    for x in np.array_split(np.asarray(points),max(1,(len(points)+chunk-1)//chunk)):
        d=x[:,None,:]-a
        ud=np.einsum('pti,ti->pt',d,u);vd=np.einsum('pti,ti->pt',d,v)
        bet=ud*vv-vd*uv;gam=vd*uu-ud*uv
        inside=(bet>=-1.e-11)&(gam>=-1.e-11)&(bet+gam<=norm2+1.e-11)&(norm>1.e-10)
        z=np.abs(np.einsum('pti,ti->pt',d,ns))/np.maximum(1.e-12,norm)
        e=x[:,None,None,:]-t
        w=np.clip(np.einsum('ptji,tji->ptj',e,seg)/length,0.,1.)
        edge=np.linalg.norm(e-w[...,None]*seg,axis=-1).min(axis=2)
        result.extend(np.where(inside,np.minimum(edge,z),edge).min(axis=1))
    return np.asarray(result)


def stacks(m,ids):
    data=[m[i][0][m[i][1]] for i in dict.fromkeys(ids) if m.get(i) is not None]
    return np.concatenate(data)


def sample_edge(points, step=.145):
    p=np.asarray(points)
    q=[]
    for a,b in zip(p,p[1:]):
        q.extend(np.linspace(a,b,max(2,int(np.linalg.norm(b-a)/step)+1)))
    return np.asarray(q)


def actual_faces(plan,m,area,groups=None,upper=None):
    out=[]
    records=plan['exposed_faces'][area]
    for group,i,face in records:
        if (groups and group not in groups) or (upper is not None and not upper(group,i,face)):
            continue
        v,f=m[i];t=v[f]; q=np.asarray(face)
        distances=np.linalg.norm(t[:,:,None,:]-q[None,None,:,:],axis=-1).min(axis=2)
        keep=(distances.max(axis=1)<.00006)&(np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)>1.e-8)
        out.extend(t[keep])
    return np.asarray(out)


def rim_belt_seams(p,g,m,plan):
    added={k:{i for _,i in value} for k,value in plan['added'].items()}
    old=set(p)-set().union(*added.values())
    old_hull=stacks(m,set(g[HULL])&old)
    br,bl,st=[stacks(m,[i for q,i in plan['added'][stage] if q in (HULL,ANCHOR)
                      and p[i].get('id')=='701' and p[i].find('color').get('hex')=='6F7275'])
               for stage in ('BowR','BowL','Stern')]
    out={}
    def seam(a,b,pts):
        da=nearest(pts,a); db=nearest(pts,b)
        an=summary(da+db);an['worst_at_m']=np.round(pts[int(np.argmax(da+db))],5).tolist()
        return an

    for sign,side,bow in ((1.,'starboard',br),(-1.,'port',bl)):
        ref=np.array(plan['seams']['bow_lower'])*[sign,1.,1.]
        out['bow_under_'+side]=seam(old_hull,bow,sample_edge(ref))
        rim=stacks(m,g[RIM]);deck=stacks(m,[i for k,i in plan['added']['BowR' if sign>0 else 'BowL'] if k==FLOOR])
        ref=np.array(plan['seams']['bow_rim'])*[sign,1.,1.]
        out['bow_shell_to_rim_'+side]=seam(bow,rim,sample_edge(ref))
        ref=np.array(plan['seams']['bow_deck_rim'])*[sign,1.,1.]
        out['bow_deck_to_rim_'+side]=seam(deck,rim,sample_edge(ref))
        for edge in ('bow_aft_boundary','bow_forward_boundary'):
            ref=np.array(plan['seams'][edge])*[sign,1.,1.]
            out[edge+'_'+side]=seam(old_hull,bow,sample_edge(ref))
        ref=np.array(plan['seams']['stern_lower'])*[sign,1.,1.]
        out['stern_under_'+side]=seam(old_hull,st,sample_edge(ref))
        ref=np.array(plan['seams']['stern_join'])*[sign,1.,1.]
        out['stern_join_'+side]=seam(old_hull,st,sample_edge(ref))
    belt=plan['details']['green_belt']
    ba=stacks(m,[i for i,_ in belt['belt']]);bb=stacks(m,[i for i,_ in belt['upper']]);y=belt['upper_y']
    for sign in (1.,-1.):
        pts=sample_edge([[sign*x,y,z] for z,x in belt['stations']]);out[f'green_band_upper_{sign:g}']=seam(ba,bb,pts)
    return out


def shape_deviations(plan,p,m):
    bow,deck,stern,_,_=source()
    new_bow=actual_faces(plan,m,'BowR',{HULL,ANCHOR},lambda _,i,f:p[i].find('color').get('hex')=='6F7275')
    new_aft=actual_faces(plan,m,'Stern',{HULL,ANCHOR},lambda _,i,f:p[i].find('color').get('hex')=='6F7275')
    # Measure both directions against the matching clipped 15x source envelope.
    def comparison(raw, actual):
        fit=np.array(list(triangles(raw)))
        po=lambda t:np.r_[t.mean(1),np.unique(t.reshape(-1,3),axis=0)]
        a=po(actual);b=po(fit);ab=nearest(a,fit);ba=nearest(b,actual)
        return dict(final_to_obj=summary(ab),obj_to_final=summary(ba),
                    worst_final_at_m=a[ab.argmax()].round(5).tolist(),worst_source_at_m=b[ba.argmax()].round(5).tolist())
    out={}
    clip_bow=[(0,0,1),(1,HAWSE_BOTTOM,1),(2,Z0,1),(2,Z1,-1)]
    out['bow_upper_right']=comparison(polygons(bow,clip_bow),new_bow)
    out['bow_upper_left']=dict(out['bow_upper_right'],mirrored=True)
    raw_aft=polygons(stern,[(1,1.54,1),(2,AFT,-1)])
    out['stern_upper']=comparison(raw_aft,new_aft)
    win_bow=[(0,0.,1),(2,132.55,1),(2,135.46,-1),(1,4.30,1),(1,6.80,-1)]
    actual_bow=polygons(new_bow,win_bow);ab=np.array(list(triangles(actual_bow)))
    out['hawse_starboard']=comparison(polygons(bow,win_bow),ab)
    out['hawse_port']=dict(out['hawse_starboard'],mirrored=True)
    win_aft=[(2,-137.58,-1),(1,1.83,1),(1,3.22,-1)]
    out['hawse_stern']=comparison(polygons(stern,win_aft),np.array(list(triangles(polygons(new_aft,win_aft)))))
    return out


def overall_shapes(p,g,m):
    h,_,s,_,_=source()
    shell_ids=[i for group in (HULL,WATER,ANCHOR) for i in g[group] if p[i].get('id')=='701'
               and p[i].find('color').get('hex') in ('6F7275','6E5041','5C4A42','77716F')]
    native=stacks(m,shell_ids)
    report={}
    for label,raw,lim in (('bow',h,(100.,142.75)),('stern',s,(-138.25,-100.))):
        z=np.linspace(*lim,300);n=0;estimated=[]
        for y in (-7.04,-5.96,-4.52,-2.77,-1.04,.36,1.54,3.11,4.25,4.87):
            for sign in (-1,1):
                a=series(raw,y,z,sign);b=series(native,y,z,sign)
                both=np.isfinite(a)&np.isfinite(b)
                n+=int((np.isfinite(a)^np.isfinite(b)).sum())
                estimated.extend(abs(a[both]-b[both]))
        report[label]=dict(summary(estimated),single_profile_samples=n)
    return report


def pipe_checks(fit,p,g,m,stage):
    probes=clearance(fit,p,g,m)
    a,b=np.array(fit['pipe']['endpoints_m']); d=b-a; axis=d/np.linalg.norm(d)
    v,f=m[probes['part']]
    angles=(v-a)@axis; ext=np.array([v[angles<angles.min()+.00006].mean(axis=0),
                                    v[angles>angles.max()-.00006].mean(axis=0)])
    e=np.array(fit['exit']);plane=np.linalg.lstsq(np.c_[e[:,0],e[:,2],np.ones(len(e))],e[:,1],rcond=None)[0]
    above=v[:,1]-np.c_[v[:,0],v[:,2],np.ones(len(v))]@plane
    # Verify the pipe lip against the actual ring-seating planes. Inclined tube
    # ends meet the deck and hull through solid cut seats.
    ring_a,ring_b=map(np.asarray,fit['rings'])
    seat_deviation=max(np.abs((ring_a-ext[0])@axis).max(),np.abs((ring_b-ext[1])@axis).max())
    bow,_,stern,_,_=source()
    cap=v[angles<angles.min()+.00006];offsets=cap-ext[0]
    exposure=[]
    side=np.sign(a[0])
    for frac in np.linspace(0.,1.,13):
        for x,y,z in a+d*frac+offsets:
            if stage=='Stern':
                section=cut(stern,1,y)
                loc=[x,x+np.sign(x or 1.)*.20,x+np.sign(x or 1.)*.37]
                edge=[q.min() for q in crossings(section,0,loc,2) if len(q)]
                if edge:
                    exposure.append(min(edge)-z)
            else:
                section=cut(bow,2,z+1.e-7)
                values=crossings(section,1,[y],0)[0]*side
                if len(values):
                    exposure.append(side*x-values.max())
    tubes={}
    for label in ('circular_mouth','circular_deck_rim'):
        reference=fit[label];start,end=np.array(reference['endpoints_m']);u=(end-start)/np.linalg.norm(end-start)
        vv,ff=m[reference['instance']];rel=vv-start;depth=rel@u
        radial=np.linalg.norm(rel-depth[:,None]*u,axis=1)
        inside=radial[radial<reference['diameter_m']*.475]
        t=dict(part=reference['instance'],inner_diameter_m=float(np.median(inside)*2.),
               inner_radial_spread_m=float(np.ptp(inside)), length_m=float(np.ptp(depth)))
        if label=='circular_mouth':
            basis=np.cross(u,[1.,0.,0.]);basis/=np.linalg.norm(basis);peri=np.cross(u,basis)
            selection=[]
            for i,item in m.items():
                if item is None or i==reference['instance']:
                    continue
                vv,ff=item
                if np.any(vv.min(0)>start+1.1) or np.any(vv.max(0)<start-1.1):
                    continue
                selection.extend(vv[ff])
            tdata=np.asarray(selection)
            rays=[]
            for r in (0.,.40,.70,.87):
                angles=np.linspace(0,2*np.pi,24,endpoint=False) if r else [0.]
                blockers=backwall=0
                for acc in angles:
                    q=start-u*.175+np.median(inside)*r*(np.cos(acc)*basis+np.sin(acc)*peri)
                    hit=ng.ray_hits(q,u,tdata)
                    blockers+=any(.00001<x<.175 for x in hit)
                    backwall+=any(.175<=x<.245 for x in hit)
                rays.append(dict(radius_fraction=r, rays=len(angles), blocked_before_lip=blockers,
                                 transition_wall_seen_beyond_lip=backwall))
            t['normal_aperture_probes']=rays
        tubes[label]=t
    probes.update(endpoint_error_m=float(np.linalg.norm(ext-[a,b],axis=1).max()),
                  tube_above_deck_m=float(max(0.,above.max())), tube_top_deck_recess_m=float(-above.max()),
                  ring_plane_join_error_m=float(seat_deviation),visible_circles=tubes,
                  hull_envelope_tube_protrusion_m=float(max(0.,max(exposure,default=0.))),
                  hull_envelope_samples=len(exposure))
    return probes


def run():
    plan=json.loads((HERE/'Build.json').read_text(encoding='utf8')); path=HERE/plan['filename']
    p,g,m=resolved(path); before,bg,bm=resolved(INPUT)
    added={i for s in plan['added'].values() for _,i in s};mod=set(plan['modified'])
    scopes=inspect_na(path);delta=compare_na(INPUT,path,allow_changed=list(map(int,mod)),
                    allow_removed=list(map(int,plan['removed'])),max_parts=PART_LIMIT,new_decimals=5)
    audit=read_geometry_audit(p,g,m,added|mod)
    w={i:gauge(*m[i]) for i,e in p.items() if e.get('id')=='701'}
    volumes={i:ng.volume(*m[i]) for i in w}
    paint={i for i,v in w.items() if p[i].get('ignorePhysics')=='true'}
    shape_ids=set(w)-paint
    geometry=dict(audit,all_701_min_width_m=min(w.values()),all_701_min_volume_m3=min(volumes.values()),
        physical_701_min_width_m=min(w[i] for i in shape_ids),physical_701_min_volume_m3=min(volumes[i] for i in shape_ids),
        subminimum_physical=[(i,w[i],volumes[i]) for i in shape_ids if w[i]<.02 or volumes[i]<.0001],
        exempt_existing_paint=len([i for i in paint if w[i]<.02 or volumes[i]<.0001]),
        axes_ok=len(w)-len(audit['front_failed']),axes_total=len(w))
    mirror={}
    native_face_key=lambda v,f:{tuple(sorted(map(tuple,np.round(points,5)))) for points in v[f]}
    for a,b in plan['details']['bow_mirror_ids'].items():
        va,fa=m[a];vb,fb=m[b]
        if native_face_key(va*REFLECT,fa)!=native_face_key(vb,fb):
            mirror[a]=b
    stock={}
    for key in ('pipe','circular_mouth','circular_deck_rim'):
        a,b=(plan['regions'][s][key]['instance'] for s in ('BowR','BowL'))
        v,_=m[a];w,_=m[b]
        stock[key]=float(np.linalg.norm((v*REFLECT)[:,None,:]-w[None,:,:],axis=2).min(axis=1).max())
    result=dict(file=path.name,sha=sha(path),obj_sha=sha(OBJ), groups={k:dict(before=len(bg.get(k,[])),after=len(g[k])) for k in g},
        structure=scopes['passed'],diff=delta['passed'],diff_errors=delta['errors'], geometry=geometry,
        exact_bow_mirror_701_failures=mirror,mirrored_701_count=len(plan['details']['bow_mirror_ids']),
        mirrored_stock_max_vertex_error_m=stock,
        seams=rim_belt_seams(p,g,m,plan),deviation=shape_deviations(plan,p,m),
        whole_end_transverse_projection=overall_shapes(p,g,m),
        channels={key:pipe_checks(fit,p,g,m,key) for key,fit in plan['regions'].items()},
        armor=armor(g,m,p), green_remaining=[i for i,e in p.items() if e.find('color').get('hex').upper() in ('00FF00','00FF00FF')],
        game_test=False)
    for name,data in [('Structure.json',scopes),('Diff.json',delta),('Verification.json',result)]:
        (HERE/name).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
    print(path.name,geometry['parts'],'structure',result['structure'],result['diff'],result['diff_errors'])
    print('Minimum physical',geometry['physical_701_min_width_m'],geometry['physical_701_min_volume_m3'],
          'below minimum',geometry['subminimum_physical'],'front',geometry['front_failed'],'folds',geometry['serious_fold'])
    print('Seams',[(k,round(v['max_m']*1000,3),v['over_1mm'],v['worst_at_m']) for k,v in result['seams'].items()])
    for zone,c in result['channels'].items():
        print('Pipe',zone,'end',c['endpoint_error_m'],'seat',c['ring_plane_join_error_m'],'above',c['tube_above_deck_m'],
            'protrusion',c['hull_envelope_tube_protrusion_m'], 'hits',[(round(t['radius_m'],4),t['blocked_rays']) for t in c['probes']],
            'normal blockers',[t['blocked_before_lip'] for t in c['visible_circles']['circular_mouth']['normal_aperture_probes']])
    print('Deviation',[(k,round(v['final_to_obj']['max_m'],4),round(v['obj_to_final']['max_m'],4))
                       for k,v in result['deviation'].items()])


if __name__=='__main__':
    run()
