from assemble_v23 import *
from v22_verify import span_check,contains,first
from v22_collision import pair_coll
from survey_side import bank,clip

def tmesh(el):
    v,f=ng.mesh(el)
    return v[f]

def verify(k,new):
    pre=k.old
    geometry={i:ng.mesh(new[i]) for i in k.roles}
    for i,(v,f) in geometry.items():
        assert ng.volume(v,f)>0 and np.isfinite(v).all(),i
        if new[i].get('id')=='701':
            assert len(np.unique(v.round(7),axis=0))==8,i
    spans=[span_check(geometry[a],geometry[b]) for a,b in k.shared]
    for i,fid in k.rail_seats:
        post=tmesh(new[i]); foot=tmesh(new[fid]); pp=geometry[i][0]
        origin=pp.mean(0)
        origin[1]=pp[:,1].min()+.023
        dd=first(origin,[0,-1,0],foot)
        assert dd<.028,(i,fid,dd)

    for rib,folds,point in k.big_ribs:
        assert contains(tmesh(new[folds[1]]),point),folds
        assert any(contains(tmesh(new[i]),point) for i in rib),rib

    fold,turn,_,_=bank()
    goal=np.unique(np.concatenate([fold,turn]).reshape(-1,3),axis=0)
    errors=[]
    for i in k.faces_by_role['blue_small_fold']:
        p=geometry[i][0].copy()
        p[:,0]=abs(p[:,0])
        errors.extend(np.linalg.norm(p[:,None]-goal[None],axis=2).min(1))
    assert max(errors)<2e-7

    changed_tri=np.concatenate([v[f] for v,f in geometry.values()],axis=0)
    region=changed_tri
    for i,p in new.items():
        if i in geometry or new[i].get('id') not in ('0','701'):continue
        c=vec(p)
        if not 10<c[1]<28 or not 3<c[2]<20 or abs(c[0])>8:continue
        v,f=ng.mesh(p)
        if clip(v[None,:,:],[-5,12,4], [5,24.2,15.5])[0]:
            region=np.concatenate((region,v[f]))
    results=Counter()
    totals=Counter()
    for key,p,deck in k.bays:
        c=region[clip(region,p-[.001,1.8,.001],p+[.001,.002,.001])]
        d=first(p,[0,-1,0],c)
        totals[key]+=1
        if key=='large' and abs(p[1]-d-deck)<1e-6:results[key]+=1
        if key=='small' and d>.40:results[key]+=1
    assert results['large']>=.82*totals['large'],(results,totals)
    assert results['small']>=.72*totals['small'],(results,totals)

    # All in-game glazing stays separated from the edited steel.
    prior=json.loads((ROOT/'work/petro_v20_windows/verification.json').read_text(encoding='utf-8'))
    windows=0
    for w in prior['features']:
        i=w['glass'];center=np.asarray(w['center']);n=np.asarray(w['normal'])
        tangent=unit(np.cross([0.,1.,0.],n))
        up=np.cross(n,tangent)
        width,height=w['dim']
        orig=tmesh(pre[i])
        for a,b in [(0,0),(-.30,-.2),(.30,-.2),(-.30,.2),(.30,.2)]:
            p=center+width*a*tangent+height*b*up+n*.092
            d=first(p,-n,orig)
            c=first(p,-n,changed_tri)
            assert np.isfinite(d) and c>=d-1e-7,(i,c,d)
            windows+=1
    relevant=[15008,15012,15013]
    collisions=[]
    for mast in relevant:
        if mast not in new:continue
        m=ng.mesh(new[mast])
        for i,x in geometry.items():
            role=k.roles[i]
            if not role.startswith(('red_rail','green_large')):continue
            if pair_coll(x,m):
                collisions.append((mast,i,role,x[0].mean(0).round(5).tolist()))
    if collisions:
        print('Mast overlap candidates',collisions)
    assert not collisions,collisions
    return {'shared_faces':len(spans),'shared_vertex_max_m':max(x[0] for x in spans),'small_fold_source_max_m':float(max(errors)),
            'small_normal_ribs':len(k.small_ribs),'green_rib_groups':len(k.big_ribs),'rail_posts_on_base':len(k.rail_seats),
            'bays_clear':dict(results),'tested_bays':dict(totals),'windows_checked':windows,'mast_collisions':len(collisions)}

