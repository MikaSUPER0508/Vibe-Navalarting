
from check_v21 import *
from foundation_v21 import ZA, ZB, YTOP
def data():
    assert A.digest(BASE)==build['input'] and A.digest(OUT)==build['output']
    assert A.digest(LIVE)==build['input']
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    for ids in gg.values():
        assert set(ids)<=set(out) and len(ids)==len(set(ids))
    protected=set(gs['Shafts and Rudder']+gs['Bow Anchors']+[i for i in ps if i not in group and i not in red])
    protected|={i for d in ARMOR_DOC['ducts'].values()
                for i in [d['id'],*[k for col in d['collars'] for k in col['parts']]]}
    assert all(A.canonical(out[i])==A.canonical(ps[i]) for i in protected)
    for i in blue:
        if i in out:
            assert not np.allclose(nb[i][0],mesh[i][0],rtol=0,atol=.00001),i
    assert not any(i in out for i in REMOVE_FINS)
    assert not any(part.find('color').get('hex').upper() in R.MARK or part.get('id')=='1669' for part in out.values())
    starts=[]
    for i,p in out.items():
        if p.get('id')!='701':
            continue
        v,f=nb[i]
        abcd=float(v[:4,2].mean()-v[4:,2].mean())
        assert abcd>0 and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1.e-9,i
        starts.append(abcd)
    relief=shell(out,gg,('Stern Hull','Deck Edges'))
    old=shell(ps,gs,('Stern Hull','Deck Edges'))
    aft={}
    for z in (-52,-53.75,-55.5,-58.4985,-61.6,-64.7,-64.9995,-66.3525):
        a=joint(relief,z,.33,3.542)
        assert a[1]<.001,(z,a)
        aft[str(z)]=a
    t=relief[(relief[:,:,2].min(1)<ZB+.002)&(relief[:,:,2].max(1)>ZA-.002)&
             (relief[:,:,1].min(1)<YTOP+.0001)&(relief[:,:,1].max(1)>YTOP-.0001)]
    foundation={}
    zs=np.linspace(ZA+.0001,ZB-.0001,1001)
    for sign in (-1,1):
        a,b=[exterior(np.c_[np.full(len(zs),YTOP+e),zs],t,sign) for e in (-1e-5,1e-5)]
        ok=np.isfinite(a)&np.isfinite(b)
        assert ok.all(),(sign,zs[~ok][:20])
        foundation[str(sign)]=float(abs(a-b).max())
        assert foundation[str(sign)]<.001
    foundation['end_frames']={str(z):joint(relief,z,-2.15,.55) for z in (ZA,ZB)}
    assert all(v[1]<.001 for v in foundation['end_frames'].values()),foundation
    t1=shell(out,gg,('Hull Midbody','Bow Hull'))
    t0=shell(ps,gs,('Hull Midbody','Bow Hull'))
    bow={}
    for z in (27,31,33,35,37,39,41,43,47,50.5,51.75,53,55.47):
        a=joint(t1,z,1.08,4.6)
        assert a[1]<.001,(z,a)
        bow[str(z)]=a
    co,cr=scan(out,gg)
    assert not co and not cr,(co,cr)
    m=shell_meshes(out,gg)
    mark=deepcopy(ARMOR_DOC)
    mark['bow_panels']=[i for k in ('Bow Hull','Deck','Anchor Recesses') for i in gg[k] if i in m]
    mark['stern_panels']=[i for i in gg['Stern Hull'] if i in m]
    ductgroups=deepcopy(gg)
    ductgroups['Bow Anchors']+= [i for i,p in out.items() if i not in group and p.get('id') in ('894','1194')]
    bores=duct_checks(out,mark,m,ductgroups)
    converted=set(build['blue']['ids']+build['red']+build['foundation_removed']['ids'])
    converted.update(i for v in build['yellow'] for i in v['new'])
    for entries in build['through'].values():
        for v in entries:
            converted.update(np.atleast_1d(v['id']).tolist())
    for entries in build['around_openings'].values():
        for v in entries:
            converted.update(v['solids'])
    for entries in build['last_sectors'].values():
        for v in entries:
            converted.update(v['new'])
    converted.intersection_update(out)
    for i in converted:
        v,f=nb[i]
        err=np.linalg.norm(v[:,None]-v[None]*M,axis=2).min(1).max()
        assert err<.001 and v[:,0].min()<0<v[:,0].max(),(i,err)
    foil=[i for i in gg['Stern Hull'] if nb[i][0][:,2].min()>-62.15 and nb[i][0][:,2].max()<-59.38
          and np.min(abs(nb[i][0][:,0]))>3.29 and np.min(nb[i][0][:,1])<-1.4]
    assert not foil,foil
    report=dict(input=build['input'],output=build['output'],obj_sha256=A.SOURCE_HASH,obj_scale=15,
                parts_prior=len(ps),parts_final=len(out),full_width_701_changed=len(converted),
                yellow_original=len(yellow),yellow_final=2*len(yellow),
                longitudinal_aft=aft,longitudinal_yellow=bow,foundation=foundation,
                native_701_count=len(starts),min_abcd_forward_m=min(starts),
                coplanar_deck_pairs=len(co),crossing_deck_pairs=len(cr),anchor_bores=bores,
                blade_removals=sorted(REMOVE_FINS),original_shaft_parts_retained=len(gs['Shafts and Rudder']),
                in_game_load=False)
    (D/'Verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('verified',len(out),len(starts),len(converted))
    print('foundation seams m',foundation)
    print('bores',{k:e['blocked_by_ship_or_liner'] for k,e in bores.items()})
if __name__=='__main__':data()

