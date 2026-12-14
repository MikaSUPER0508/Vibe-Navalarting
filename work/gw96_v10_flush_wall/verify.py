from itertools import product
import json

from refit import D, MODEL, PAINT, bary, color, intersections, native, np, read, roof, sha, ET, src_edge, source_mesh, edge_at, actual_edge


def joint_samples(q,s):
    a,b=q[[6,2] if s==1 else [7,3]]
    t=np.linspace(0.,1.,43)[:,None]
    return a+(b-a)*t


def fold_check(points):
    cube=np.array(list(product([1.,0.],repeat=3)))[:,[2,1,0]]
    loc=np.array(list(product([.025,.25,.5,.75,.975],repeat=3)))
    mm=np.where(cube[None],loc[:,None],1-loc[:,None])
    mat=np.stack([mm[:,:,[j for j in range(3) if j!=i]].prod(axis=2)*(2*cube[:,i]-1)
                  for i in range(3)],axis=1)
    return float((np.linalg.det(mat@points[:,None])*np.sign(np.linalg.det(mat[0]@cube))).min())


def verify():
    data=json.loads((D/'Build.json').read_text(encoding='utf8'))
    layout=json.loads((D/'V9_layout.json').read_text(encoding='utf8'))
    root,p,g=read(MODEL); r0,p0,g0=read(D/'input.na')
    assert sha(MODEL)==data['candidate_sha256']
    assert len(p)==len(root.findall('./ship/part'))==len(g)==data['parts']
    assert sha(D/'input.na')==data['input_sha256'] and sha(D/'gw96hull.obj')==data['obj_sha256']
    assert list(sorted(p0.keys()-p.keys()))==data['deleted'] and list(sorted(p.keys()-p0.keys()))==data['added']
    assert {e.get('id') for e in p.values()}=={'701'}
    for i in p.keys()&p0.keys()-set(data['changed']):
        assert ET.tostring(p[i])==ET.tostring(p0[i]),i
    groups=root.findall('./ship/partGroups/group'); groups0=r0.findall('./ship/partGroups/group')
    seen=set()
    for new,previous in zip(groups,groups0):
        ids=set(map(int,new.get('ids').split(',')))
        prior_ids=set(map(int,previous.get('ids').split(',')))
        assert ids&set(p0)==prior_ids-set(data['deleted']) and not(ids&seen) and int(new.get('primary')) in ids
        assert new.get('name')==previous.get('name') and new.get('hotkey')==previous.get('hotkey')
        seen.update(ids)
    assert seen==set(p)
    w=np.array(list(g.values()))
    f=w[:,native.F[:2]]
    assert np.isfinite(w).all() and min(native.volume(q,native.F) for q in w)>0
    assert np.all(np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0])[:,:,2].sum(1)>0)
    assert np.all(w[:,:4,2].mean(1)>w[:,4:,2].mean(1))
    all_walls=sum(data['walls'].values(),[])
    fold=fold_check(np.array([g[i] for i in all_walls])); assert fold>0,fold
    assert all(color(p[i])==PAINT and p[i].get('ignorePhysics')!='true' for i in all_walls)

    aft,terrain,rims=roof(g0,p0,layout)
    stats={}
    for s in (1,-1):
        key=str(s); pre=layout['walls'][0 if s==1 else 1:-1:2]
        actual=actual_edge(g,rims,aft,s)
        assert np.linalg.norm(actual-np.array(data['actual_rails'][key]),axis=1).max()<.00001
        now=data['walls'][key]
        # Independently reconstruct each seam from the real adjacent rim or
        # upper shoulder surface, and compare corresponding 3D points.
        qs=np.concatenate([joint_samples(g[i],s) for i in now])
        from_aft=qs[:,2]<-60.-1.e-7
        alt=np.stack([np.interp(qs[:,2],actual[:,2],actual[:,k]) for k in range(3)],axis=1)
        alt[from_aft]=np.array([edge_at(aft,z,s) for z in qs[from_aft,2]])
        gap=float(np.linalg.norm(qs-alt,axis=1).max())
        assert gap<.001,(key,gap)
        top_corners=np.array([g[i][[0,4] if s==1 else [1,5]] for i in now]).reshape(-1,3)
        delta_x=s*(top_corners[:,0]-np.interp(top_corners[:,2],actual[:,2],actual[:,0]))
        assert abs(delta_x).max()<.001

        was=np.concatenate([joint_samples(g0[i],s) for i in pre])
        setback=s*(np.interp(was[:,2],actual[:,2],actual[:,0])-was[:,0])
        turn_errors=[]
        for i,j in zip(now[:-2],now[1:-1]):
            turn_errors.append(float(np.linalg.norm(g[i][:4]-g[j][4:],axis=1).max()))
        n,m=now[-2:]
        side_pair=[0,2] if s==1 else [1,3]
        turn_errors.append(float(np.linalg.norm(g[n][side_pair]-g[m][np.array(side_pair)+4],axis=1).max()))
        assert max(turn_errors)<.001

        support=[]
        for i in now:
            q=g[i]
            pts=(bary(40)@q[native.F[10:12]]).reshape(-1,3)
            queries=pts[:,[0,2]].copy()
            x=np.interp(queries[:,1],actual[:,2],actual[:,0])
            edge=np.isclose(queries[:,0],x,rtol=0,atol=.000005)
            queries[edge,0]-=s*.00002
            fore=queries[:,1]>106.9009
            queries[fore,1]-=.00003
            ref=intersections(terrain,queries,(0,2),1)
            assert np.isfinite(ref).all(),(i,pts[~np.isfinite(ref)][:5])
            support.extend((ref-pts[:,1])[~edge&~fore])
        assert min(support)>-.001 and max(support)<.05,(s,min(support),max(support))

        obj=source_mesh()
        zz=[-66.69741,-60.,-20.,0.,40.,60.,81.,96.,104.,106.6]
        stations=[]
        for z in zz:
            ref=src_edge(obj,z,s)
            cached=np.array([np.interp(z,actual[:,2],actual[:,k]) for k in range(3)])
            stations.append(dict(z_m=z,obj_edge=ref.tolist(),shell_edge=cached.tolist(),
                                 delta_mm=((cached-ref)*1000).tolist()))
        stats[key]=dict(old_main_setback_mm=float(setback[was[:,2]>=-59.99].max()*1000),
                        old_aft_setback_mm=float(setback.max()*1000),new_outer_joint_max_mm=gap*1000,
                        min_root_embed_mm=min(support)*1000,max_root_embed_mm=max(support)*1000,
                        wall_end_joint_max_mm=max(turn_errors)*1000,obj_sections=stations)
    last_port=g[data['walls']['-1'][-1]]; last_starboard=g[data['walls']['1'][-1]]
    stem_join=float(np.linalg.norm(last_port[[0,2,4,6]]-last_starboard[[1,3,5,7]],axis=1).max())
    assert stem_join<.001
    result=dict(input_parts=len(p0),total_701=len(p),forward_701=len(p),freeform_count=0,wall_solids=len(all_walls),
                starboard=stats['1'],port=stats['-1'],bow_centerline_joint_mm=stem_join*1000,
                min_sampled_jacobian=fold,candidate_sha256=sha(MODEL),game_editor_verified=False)
    (D/'Verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps({k:({a:b for a,b in v.items() if a!='obj_sections'} if isinstance(v,dict) else v)
                      for k,v in result.items()},indent=2))


if __name__=='__main__':
    verify()
