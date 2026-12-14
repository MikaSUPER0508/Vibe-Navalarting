from build_v9 import *
from validate_v8 import read, canonical, screen_qa
from collections import Counter

def decoded(parts):
    return [p for p in parts if p.get('id') in ('701','0')]

def seam(name,axis,z,qs,left,right):
    p=plant(decoded(left),axis,z,True)
    q=plant(decoded(right),axis,z,False)
    s=samples(np.asarray(qs),.045)
    s=np.r_[s,s*[-1,1,1]]
    a,b=closest(s,p),closest(s,q)
    m=float(max(a.max(),b.max())*1000)
    print(name,len(s),m,flush=True)
    return {'samples':len(s),'left_mm':a.max()*1000,'right_mm':b.max()*1000,'max_mm':m}

def surfaces(parts,ids,condition):
    t=[]
    for i in ids:
        v,f=R.actual(parts[i])
        if condition(v):
            t.extend(v[f])
    return np.array(t)

def qa():
    _,old,og=read(INPUT)
    _,new,ng=read(MODEL)
    data=json.loads((D9/'build_v9.json').read_text('utf8'))
    assert data['sha256']==R.digest(MODEL)
    assert data['input']==R.digest(INPUT)
    assert not any(i in new for i in data['marked'])
    retained=set(old)-{int(i) for i in data['removed']}-{int(i) for i in data['changed']}
    assert retained and all(canonical(new[i])==canonical(old[i]) for i in retained)
    allids=[i for ids in ng.values() for i in ids]
    assert set(allids)==set(new) and len(allids)==len(new)
    oldstock=[(i,old[i].get('id')) for i in og['Bow Anchors']]
    assert oldstock==[(i,new[i].get('id')) for i in ng['Bow Anchors']]
    positive=[]
    folds=[]
    for i,p in new.items():
        if p.get('id')!='701':continue
        v,f=R.actual(p)
        d=v[:4,2].mean()-v[4:,2].mean()
        n=B.normal(v[f[:2]]).sum(0)[2]
        assert d>0 and n>0 and N.volume(v,f)>1e-9,(i,d,n)
        val=B.jacobian_min(v[:4],v[4:])
        if val< -1e-8:folds.append((i,val))
        positive.append(float(d))
    assert not folds,folds
    details=data['details']
    caprows=[np.array(x) for x in details['stern_cap_rows']]
    stern=[np.array(x) for x in details['stern_run_rows']]
    bow=np.array(details['bow_upper_rows'])
    bow_old=np.asarray(json.loads((D9.parent/'grozovoi_v8'/'build_v8.json').read_text('utf8'))['details']['bow_rows'])
    allwood=list(new.values())
    hull=[new[i] for g in ('Hull Midbody','Stern Hull','Bow Hull','Anchor Recesses','Shafts and Rudder') for i in ng[g]]
    added=[new[int(i)] for i in data['added']]
    joins={'cap_to_run':seam('cap_to_run',2,CAP_Z,caprows[0],hull,hull),
           'aft_to_midbody':seam('aft_to_midbody',2,AFT_Z,stern[0],hull,hull),
           'bow_to_body':seam('bow_to_body',2,BOW_Z,details['bow_shared_input'],hull,hull),
           'bow_lower_to_upper':seam('bow_lower_to_upper',1,Y,bow_old[:,-1,:],hull,hull)}
    for row in caprows[1:-1]:
        tag='cap'+str(row[0,2])
        joins[tag]=seam(tag,2,row[0,2],row,hull,hull)
    for row in stern[1:-1]:
        tag='aft'+str(row[0,2])
        joins[tag]=seam(tag,2,row[0,2],row,hull,hull)
    assert all(v['max_mm']<=1 for v in joins.values()),joins
    g=screen_qa(new,ng)
    print('screen',g,flush=True)
    assert all(x['screens_hit']==1127 and x['deck_outside_1mm']==0 for x in g.values()),g

    anchor_tri=surfaces(new,ng['Bow Hull']+ng['Anchor Recesses'],
        lambda v: v[:,2].max()>60.3 and v[:,2].min()<63.1 and v[:,1].max()>3.05)
    recess_pts=np.array([[yy,zz] for zz in np.linspace(60.65,62.55,40) for yy in np.linspace(3.20,5.16,39)])
    a,b=[exterior(recess_pts,anchor_tri,sign) for sign in (-1,1)]
    common=np.isfinite(a)&np.isfinite(b)
    mirror_mm=float(np.max(abs(a[common]-b[common]))*1000)
    # Positional symmetry uses the actual triangles. Non-planar mirrored 701
    # quads can use opposite diagonals despite sharing the same vertices.
    assert common.all()
    print('anchor recess sampled coverage',common.sum(),'offset',mirror_mm,flush=True)
    ar=[i for i in ng['Anchor Recesses']]
    mirrored=np.concatenate([R.actual(new[i])[0] for i in ar])
    right=mirrored[mirrored[:,0]>.01]
    left=mirrored[mirrored[:,0]<-.01]*[-1,1,1]
    assert len(right)==len(left)
    closest_delta=float(np.linalg.norm(right[:,None]-left,axis=2).min(axis=1).max()*1000)
    assert closest_delta<=1,closest_delta
    source=D9.parent/'thunder_stage1/雷暴.obj'
    report=dict(marked_input_sha256=R.digest(INPUT),save_sha256=R.digest(MODEL),source_obj_sha256=R.digest(source),
        parts=len(new),building_parts=Counter(p.get('id') for p in new.values()),marked_replaced=len(data['marked']),
        untouched_v8_parts=len(retained),checked_701=len(positive),largest_join_mm=max(v['max_mm'] for v in joins.values()),
        minimum_abcd_forward_m=min(positive),world_space_join_tolerance_mm=1.,seams=joins,screens=g,
        anchor_pair=oldstock,anchor_vertex_mirror_delta_mm=closest_delta,anchor_ray_mirror_delta_mm=mirror_mm,
        runtime_verified=False)
    (OUT/'Grozovoi_V9_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('Verification complete',len(new),len(positive),len(retained),len(joins),flush=True)

if __name__=='__main__':qa()

