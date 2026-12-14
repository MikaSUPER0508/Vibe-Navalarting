from assemble_v22 import *
from probe import vec
sys.path.insert(0,str(D.parent/'petro_v21_wind_deflector'))
from validation import span_check,contains,first

def group_mesh(elements,criteria):
    mesh=[]
    for i,p in elements.items():
        if p.get('id') not in ('0','701'):continue
        if not criteria(i,p):continue
        v,f=ng.mesh(p)
        mesh.extend(v[f])
    return np.asarray(mesh)

def verify(old,new,replace,add,trace,pairs,rail_audit,ribs,ext,red_inside,n,backing,wide,lip,folds,baserun):
    geom={i:ng.mesh(new[i]) for i in (set(add)|set(RED)|set(YELLOW)|{i+1 for i in YELLOW})}
    for i,(v,f) in geom.items():
        assert np.isfinite(v).all() and ng.volume(v,f)>0,(i,ng.volume(v,f))
        if new[i].get('id')=='701':
            assert len(np.unique(v.round(6),axis=0))==8
            assert ng.convex_error(v,f)<.001,(i,ng.convex_error(v,f))
    face_errors=[span_check(geom[a],geom[b]) for a,b in pairs]
    for j,i in enumerate(YELLOW):
        a,f=ng.mesh(old[i]);v,g=geom[i]
        assert np.max(abs(a[[2,3,6,7]]-v[[2,3,6,7]]))<.000025
        assert np.max(abs((a[[0,1,4,5]]+a[[2,3,6,7]])*.5-v[[0,1,4,5]]))<.000025
        face_errors.append(span_check(geom[i],geom[i+1]))
        if j:face_errors.append(span_check(geom[YELLOW[j-1]],geom[i]))
    for post,foot in rail_audit:
        p,pf=geom[post];f,ff=geom[foot]
        origin=p.mean(0);y=p[:,1].min()
        origin[1]=y+.025
        dist=first(origin,[0,-1,0],f[ff])
        assert np.isfinite(dist) and dist<.026,(post,foot,dist)
    rail_bars=[i for i,v in trace.items() if v=='railing_bar']
    upper_points=[]
    for j,i in enumerate(RED):
        for u in np.linspace(.07,.93,13):
            point=wide[j]+u*(wide[j+1]-wide[j])
            x,z=point+n[j]*.086
            upper_points.append((j,x,z))
    largest_ret=0.
    parts_tri={i:v[f] for i,(v,f) in geom.items() if i in trace or i in RED}
    new_tri=np.concatenate(list(parts_tri.values()))
    around=group_mesh(new,lambda i,p:i not in geom and 19<vec(p)[1]<32 and abs(vec(p)[0])<6 and 1.5<vec(p)[2]<12)
    whole=np.concatenate([new_tri,around])
    clear=0
    for j,x,z in upper_points:
        q=np.array([x,23.50,z])
        cand=whole[clip(whole,q-[.003,1.56,.003],q+[.003,.04,.003])]
        distance=first(q,[0,-1,0],cand)
        if abs(distance-(23.5-22.0885))<1e-6:clear+=1
    assert clear>=52,(clear,len(upper_points))
    seated=0
    for j,u,row in ribs:
        for i in row:
            assert ng.volume(*geom[i])>0
        w=ext[j]+u*(ext[j+1]-ext[j])
        p=np.array([*(w+n[j]*(baserun-.002)),]) # X and Z in the same normal section
        origin=xz([p],22.10)[0]
        keys=[i for i,k in trace.items() if k=='large_shelf']
        assert any(first(origin,[0,-1,0],parts_tri[i])<.014 for i in keys),(j,u,origin)
        # A point 1 mm inboard of the rim's outside vertex lies inside both
        # the center height of the rib and the middle external plate.
        y=23.29
        probe_pos=xz([w+n[j]*.069],y)[0]
        assert any(contains(parts_tri[i],probe_pos) for i in row),(j,u,row,probe_pos)
        assert contains(parts_tri[folds[j][1]],probe_pos),(j,u,probe_pos)
        seated+=1
    assert seated==len(ribs)
    for i in RED:
        v,f=geom[i]
        assert abs(np.ptp(v[:,1])-(23.2575-21.9755))<3e-8
    return dict(checked_shared_faces=len(face_errors),max_shared_error_m=max(x[0] for x in face_errors),
                seated_posts=len(rail_audit),post_count=sum(1 for i in trace if trace[i]=='railing_post'),
                rail_bar_count=len(rail_bars),clear_vertical_bay_checks=clear,
                checked_vertical_bay_points=len(upper_points),seated_new_ribs=seated)




