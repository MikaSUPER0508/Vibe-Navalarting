from itertools import product
import json

from build_v9 import D, MODEL, RED, PAINT, ET, bary, color, intersections, native, np, read, sha, tris, wall_support, source_obj, ring_levels


def gap_line(a,b):
    segments = b[1:]-b[:-1]
    v = a[:,None]-b[:-1]
    lengths = np.linalg.norm(segments,axis=1)
    ok=lengths>1.e-7
    axis=segments[ok]/lengths[ok,None]
    diff=v[:,ok]-np.clip(np.einsum('ijk,jk->ij',v[:,ok],axis),0,lengths[ok])[...,None]*axis
    return float(np.linalg.norm(diff,axis=2).min(1).max())


def corners(g,ids,fore):
    k=0 if fore else 4
    sq=np.array([g[i][[k,k+2]] for i in ids]).reshape(-1,3)
    return sq[sq[:,1].argsort()]


def fold_check(world):
    cube=np.array(list(product([1.,0.],repeat=3)))[:,[2,1,0]]
    loc=np.array(list(product([.025,.25,.5,.75,.975],repeat=3)))
    mm=np.where(cube[None],loc[:,None],1-loc[:,None])
    mat=np.stack([mm[:,:,[j for j in range(3) if j!=i]].prod(axis=2)*(2*cube[:,i]-1)
                  for i in range(3)],axis=1)
    return float((np.linalg.det(mat@world[:,None])*np.sign(np.linalg.det(mat[0]@cube))).min())


def verify():
    b=json.loads((D/'Build.json').read_text(encoding='utf8'))
    root,p,g=read(MODEL); r0,p0,g0=read(D/'input.na')
    assert sha(MODEL)==b['candidate_sha256'] and sha(D/'input.na')==b['input_sha256']
    assert sha(D/'gw96hull.obj')==b['obj_sha256'] and sha(D/'Reference_Side.png')==b['side_reference_sha256']
    assert len(p)==len(g)==len(root.findall('./ship/part'))==b['parts']
    assert {q.get('id') for q in p.values()}=={'701'} and all(q.find('advancedHullDesign') is None for q in p.values())
    assert set(p)-set(p0)==set(b['added']) and set(p0)-set(p)==set(b['deleted'])
    for i in (p0.keys()&p.keys())-set(b['changed']):
        assert ET.tostring(p0[i])==ET.tostring(p[i]),i
    gs=root.findall('./ship/partGroups/group'); gs0=r0.findall('./ship/partGroups/group')
    assert [(e.get('name'),e.get('hotkey')) for e in gs]==[(e.get('name'),e.get('hotkey')) for e in gs0]
    seen=set()
    for new,old in zip(gs,gs0):
        ids={int(i) for i in new.get('ids').split(',')}
        permitted={int(i) for i in old.get('ids').split(',')}-set(b['deleted'])
        assert set(p0)&ids==permitted and int(new.get('primary')) in ids and not seen&ids
        seen.update(ids)
    assert seen==p.keys()
    points=np.array(list(g.values()))
    assert np.isfinite(points).all() and min(native.volume(q,native.F) for q in points)>0
    f=points[:,native.F[:2]]
    assert np.all(np.cross(f[:,:,1]-f[:,:,0],f[:,:,2]-f[:,:,0])[:,:,2].sum(1)>0)
    assert np.all(points[:,:4,2].mean(1)>points[:,4:,2].mean(1))
    fold=fold_check(np.array([g[i] for i in b['changed']+b['added']]))
    assert fold>0,fold

    deck_gap=0.; thickness=[]; top_drift=0.
    for a,s in b['deck_layers']:
        assert p[a].get('ignorePhysics')=='true' and p[a].find('color').get('deckType')=='Wooden'
        assert p[s].get('ignorePhysics')!='true' and color(p[s])==PAINT and p[s].find('color').get('deckType') is None
        up=[0,1,4,5]; dn=[2,3,6,7]
        q=g[a]; top_drift=max(top_drift,float(np.linalg.norm(q[up]-g0[a][up],axis=1).max()))
        thickness.extend(q[up,1]-q[dn,1]); deck_gap=max(deck_gap,float(np.linalg.norm(q[dn]-g[s][up],axis=1).max()))
    assert deck_gap<.001 and top_drift<.001 and max(abs(np.array(thickness)-.045))<.00001

    roof=wall_support(g0,p0,b['cap_bays'])
    wall_gap=0.; seat_depth=[]
    for wi in b['walls']:
        assert p[wi].get('ignorePhysics')!='true'
        v=g[wi]
        pts=(bary(28)@v[native.F[10:12]]).reshape(-1,3)
        support=intersections(roof,pts[:,[0,2]],(0,2),1)
        assert np.isfinite(support).all(),(wi,pts[~np.isfinite(support)][:10])
        seat_depth.extend(support-pts[:,1])
    assert min(seat_depth)>-.001 and max(seat_depth)<.09,(min(seat_depth),max(seat_depth))
    for sign in (0,1):
        line=b['walls'][sign:-1:2]
        for i,j in zip(line,line[1:]):
            wall_gap=max(wall_gap,float(np.linalg.norm(g[i][:4]-g[j][4:],axis=1).max()))
        wall_gap=max(wall_gap,float(np.linalg.norm(g[line[-1]][[0,2] if sign==0 else [1,3]]-
                                                   g[b['walls'][-1]][[4+sign,6+sign]],axis=1).max()))
    assert wall_gap<.001

    bow_checks={}
    obj=source_obj()
    for name,bottom,top,paint in [('upper',.75,7.25,PAINT),('lower',None,0.,RED)]:
        old=b[name+'_old']; ids=b[name+'_new']; vs=tris(g,ids); before=tris(g0,old)
        start=b[name+'_start']
        yy=np.arange(.751,7.25,.061) if name=='upper' else np.arange(-6.802,0,.061)
        zz=np.arange(start,107.,.10); ys,zs=np.meshgrid(yy,zz)
        query=np.c_[ys.ravel(),zs.ravel()]
        o=intersections(before,query,(1,2),0); n=intersections(vs,query,(1,2),0)
        assert np.isfinite(o).tolist()==np.isfinite(n).tolist(),name
        f=np.isfinite(o)
        max_delta=float(abs(o[f]-n[f]).max()); p95=float(np.percentile(abs(o[f]-n[f]),95))
        volume0=sum(native.volume(g0[i],native.F) for i in old)
        volume1=sum(native.volume(g[i],native.F) for i in ids)
        assert abs(volume1/volume0-1)<.01

        # Read back both rail interfaces relative to the final V8 belt/trim,
        # including points in the middle of each native longitudinal face.
        maximum=0.
        pairs=[(top,-1)] if bottom is None else [(bottom,0),(top,-1)]
        for level,k in pairs:
            line=np.array([r[k] for r in b[name+'_rings']])
            u=np.linspace(1.e-4,1-1.e-4,83)[:,None]
            fits=np.concatenate([a+(z-a)*u for a,z in zip(line,line[1:])])
            for s in (-1,1):
                axis=np.array([s,1,1]); mapped=intersections(vs*axis,fits[:,1:],(1,2),0)
                assert np.isfinite(mapped).all()
                maximum=max(maximum,float(abs(mapped-fits[:,0]).max()))
        assert maximum<.001,(name,maximum)

        count=len(b['first_'+name+'_fine'])-1
        n_coarse=len(b[name+'_rings'][1])-1
        fwd=corners(g,ids[:count],True); aft=corners(g,ids[count:count+n_coarse],False)
        fine_joint=max(gap_line(fwd,aft),gap_line(aft,fwd))
        nxt=count+n_coarse
        remaining=len(b[name+'_rings'])-3
        for j in range(remaining):
            a=corners(g,ids[nxt-n_coarse:nxt],True)
            d=corners(g,ids[nxt:nxt+n_coarse] if j<remaining-1 else ids[nxt:],False)
            fine_joint=max(fine_joint,gap_line(a,d),gap_line(d,a))
            nxt+=n_coarse
        assert fine_joint<.001,(name,fine_joint)
        new_tail=corners(g,ids[:count],False)
        keep=[i for i,v in g0.items() if color(p0[i])==paint and v[:,2].min()<start-.01 and abs(v[:,2].max()-start)<1.e-5
              and v[:,1].max()<=top+1.e-5]
        old_tail=ring_levels(np.concatenate([g0[i][:4] for i in keep]),start)
        entry=max(gap_line(new_tail,old_tail),gap_line(old_tail,new_tail))
        assert entry<.001,(name,entry)
        source_x=intersections(obj,query,(1,2),0)
        # Report the original stem separately through the V8 outline checks.
        # Its native bevel intentionally differs slightly from the OBJ tip.
        against_obj=f&np.isfinite(source_x)&(query[:,1]<98.)
        offsets=abs(n[against_obj]-source_x[against_obj])
        bow_checks[name]=dict(parts_before=len(old),parts_after=len(ids),lateral_shift_p95_m=p95,
                              lateral_shift_max_m=max_delta,end_joint_max_gap_m=max(maximum,fine_joint,entry),
                              volume_before_m3=volume0,volume_after_m3=volume1,
                              obj_comparison_range_z_m=[start,98.],obj_lateral_deviation_p95_m=float(np.percentile(offsets,95)),
                              obj_lateral_deviation_max_m=float(offsets.max()),obj_section_ray_samples=len(offsets))
        if name=='upper':
            focal=against_obj&(query[:,1]<70.0001)
            focal_delta=abs(n[focal]-source_x[focal])
            bow_checks[name].update(focal_z_range_m=[40.,70.],focal_obj_p95_m=float(np.percentile(focal_delta,95)),
                                    focal_obj_max_m=float(focal_delta.max()),focal_obj_samples=len(focal_delta))
    s=dict(input_parts=len(p0),output_parts=len(p),forward_701_count=len(p), freeform_count=0,
           wood_deck_plate_count=len(b['deck_layers']),deck_thickness_m=[min(thickness),max(thickness)],
           main_deck_top_drift_max_m=top_drift,deck_to_support_joint_max_m=deck_gap,
           wall_count=len(b['walls']),wall_bearing_depth_m=[min(seat_depth),max(seat_depth)],wall_join_max_m=wall_gap,
           bow=bow_checks,new_part_min_jacobian=fold,candidate_sha256=sha(MODEL),in_game_verified=False)
    (D/'Verification.json').write_text(json.dumps(s,indent=2),encoding='utf8')
    print(json.dumps(s,indent=2))


if __name__=='__main__':
    verify()
