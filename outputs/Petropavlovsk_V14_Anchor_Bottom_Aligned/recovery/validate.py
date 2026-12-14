from basis import *
from align_liner import SUPPORT_IDS,sill_path,sill_at
from fit_bottom import blue_lip
from scipy.spatial import cKDTree


def measure_edges(before,after,by):
    sill,shell=sill_path(by)
    lip,front_skin=blue_lip(by)
    z=np.linspace(sill[0,2]+.00018,106.99983,721)
    x,y,slope=sill_at(sill,shell,z)
    under_lip=z<=lip[-1,2]
    yr=np.where(under_lip,np.interp(z,lip[:,2],lip[:,1]),y)
    xr=np.where(under_lip,np.interp(z,lip[:,2],lip[:,0]),x)
    lip_rays=np.c_[yr,z]
    reports={}
    for label,t in [('before',before),('after',after)]:
        for side in (1,-1):
            w=outside_x(lip_rays,t,side)
            ok=np.isfinite(w)
            diff=w[ok]-xr[ok]
            width_mm=np.abs(diff)*1000
            near=np.c_[y-.014,z]
            hull=outside_x(near,shell,side)
            liner=outside_x(near,t,side)
            part_slope=outside_x(np.c_[yr+.07,z],t,side)
            report=dict(side=side,samples=len(z),missing=int((~ok).sum()),
                        median_mm=float(np.median(width_mm)),p95_mm=float(np.quantile(width_mm,.95)),
                        maximum_mm=float(width_mm.max()),max_outward_mm=float(diff.max()*1000),
                        additional_under_sill_protrusions=int(((liner>hull+.002)&np.isfinite(hull)).sum()),
                        attached_band_samples=int(np.isfinite(part_slope).sum()))
            if label=='after':
                assert ok.all() and width_mm.max()<.026*1000, report
                assert report['p95_mm']<13. and report['additional_under_sill_protrusions']==0,report
            reports[f'{label}_{side}']=report
    # Independently verify that the bottom extends into the receiving solid.
    for side in (1,-1):
        point=np.c_[y-.026,z]
        a=outside_x(point,after,side);b=outside_x(point,shell,side)
        assert np.isfinite(a).all() and np.isfinite(b).all()
        keep=np.isfinite(a)&np.isfinite(b)
        assert np.quantile(b[keep]-a[keep],.001)>.001
    return reports


def supports_and_anchors(by,t_old,t_new):
    clearances=[]
    for i in (58,59,60,61,245,246,247,248):
        part=by[i];v,f=actual_mesh(part)
        sign=np.sign(v[:,0].mean())
        tri=v[f]
        samples=np.concatenate([v,tri.mean(1),(tri[:,0]+tri[:,1])*.5,(tri[:,0]+tri[:,2])*.5,(tri[:,1]+tri[:,2])*.5])
        samples=samples[(samples[:,2]>102.49998)&(samples[:,2]<107.00002)]
        if not len(samples):
            continue
        old=outside_x(samples[:,[1,2]],t_old,sign)
        new=outside_x(samples[:,[1,2]],t_new,sign)
        allow=sign*samples[:,0]+.003
        count_before=int(np.sum(old>allow));count_after=int(np.sum(new>allow))
        assert not np.any((new>allow)&(old<=allow)), (i,count_before,count_after)
        clearances.append(dict(part=i,samples=len(samples),old_inside=count_before,new_inside=count_after))
    supports=[]
    for top,bottom in ((62,65),(63,64)):
        a,fa=actual_mesh(by[top]);b,fb=actual_mesh(by[bottom])
        upper=a[abs(a[:,1]-a[:,1].min())<.00003];lower=b[abs(b[:,1]-b[:,1].max())<.00003]
        mismatch=max(cKDTree(upper).query(lower)[0].max(),cKDTree(lower).query(upper)[0].max())
        assert mismatch<.00003
        low=np.unique(np.round(b[abs(b[:,1]-b[:,1].min())<.00003],7),axis=0)
        assert len(low)==2
        point=low[0]+np.linspace(0,1,49)[:,None]*(low[1]-low[0])
        s=np.sign(point[:,0].mean());reach=outside_x(point[:,[1,2]],t_new,s)-s*point[:,0]
        assert np.isfinite(reach).all() and reach.min()>.01
        supports.append(dict(upper=top,lower=bottom,type=6,retained=True,base_samples=len(point),
                             wedge_pair_mate_gap_m=float(mismatch),minimum_liner_overlap_m=float(reach.min())))
    return supports,clearances


def main():
    old_root,old,part,(v0,f0,_) = inputs()
    aid=int(part.get('instanceId'))
    candidate=D/'candidate.na'
    new_root,new=load(candidate)
    assert old.keys()==new.keys() and len(old)==STATE['parts']
    changed=[i for i in old if canon(old[i])!=canon(new[i])]
    assert changed==[aid] and all(old[i].get('id')=='6' for i in SUPPORT_IDS)
    old_header=copy.deepcopy(old_root);new_header=copy.deepcopy(new_root)
    for r in (old_header,new_header):
        s=r.find('ship');s[:]=[e for e in s if e.tag!='part']
    assert canon(old_header)==canon(new_header)
    p=copy.deepcopy(old[aid]);q=copy.deepcopy(new[aid])
    for e in (p,q):
        e.find('advancedHullDesign/payload').text=''
    assert canon(p)==canon(q)
    v,f,_=read_freeform(D/'candidate_mesh.txt',new[aid]);t=v[f];before=v0[f0]
    edge=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
    assert np.all(np.unique(edge,axis=0,return_counts=True)[1]==2)
    assert np.isfinite(v).all() and np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1).min()>1e-11
    sym=cKDTree(v).query(v*[-1,1,1])[0].max();assert sym<2e-5
    assert abs(ng.volume(v,f)-ng.volume(v0,f0))<2.0
    edges=measure_edges(before,t,new)
    supports,hardware=supports_and_anchors(new,before,t)
    status=dict(input_sha256=sha(SOURCE),candidate_sha256=sha(candidate),actual_mesh_sha256=sha(D/'candidate_mesh.txt'),
                parts=len(new),changed=changed,rigid_scope_verified=True,sill=edges,supports=supports,hardware=hardware,
                mesh=dict(vertices=len(v),faces=len(f),closed=True,mirror_mm=float(sym*1000),volume_m3=float(abs(ng.volume(v,f)))),
                in_game_tested=False)
    write_json(D/'validation.json',status)
    print('parts and closed mesh:',status['parts'],status['mesh'])
    print('sill:',edges)
    print('6 supports:',supports)
    print('anchors:',hardware)


if __name__=='__main__':
    main()
