from build_v23 import *
from fair_v23 import ENTRY, LOW, HIGH, stop
from verify_v19 import mesh as cat
from verify_v18 import shell_meshes, duct_checks
from validate_v8 import exterior
from deck_overlap import scan

TOL=.001
_,new,groups=R.read(OUT)
b=json.loads((D/'Build.json').read_text('utf8'))
nw={i:R.geom(p) for i,p in new.items()}


def check_lower_bow(before,after):
    gaps={}
    eps=.00001
    for y in (LOW,HIGH):
        z=np.linspace(ENTRY+1e-4,stop(y)-.0001,801)
        results=[]
        for sign in (-1,1):
            a,c=[exterior(np.c_[np.full(len(z),q),z],after,sign) for q in (y-eps,y+eps)]
            assert np.isfinite(a).all() and np.isfinite(c).all()
            results.append(float(np.hypot(a-c,2*eps).max()))
        gaps[f'course_y_{y}']=max(results)
    for name,boundary in [('stem',stop),('aft',lambda y:ENTRY)]:
        results=[]
        y=np.linspace(LOW+.0001,HIGH-.0001,201)
        for sign in (-1,1):
            z=boundary(y)
            a,c=[exterior(np.c_[y,np.broadcast_to(z+q,y.shape)],after,sign) for q in (-eps,eps)]
            assert np.isfinite(a).all() and np.isfinite(c).all()
            results.append(float(np.hypot(a-c,2*eps).max()))
        gaps[name]=max(results)
    assert max(gaps.values())<=TOL,gaps
    metric={}
    for y in (.56,1.1,1.65,2.02,2.45,2.62):
        z=np.linspace(55.56,min(65.1,stop(y)-.19),320)
        values=[exterior(np.c_[np.full(len(z),y),z],t,1) for t in (before,after)]
        angles=[float(np.degrees(abs(np.diff(np.arctan(np.diff(v)/np.diff(z)))).max())) for v in values]
        assert np.isfinite(angles).all() and angles[1]<angles[0],(y,angles)
        metric[str(y)]=dict(zip(('V22','V23'),angles))
    symmetric=b['lower_bow']['new']
    for i in symmetric:
        v=nw[i][0]
        assert (v[:,0].max()>0>v[:,0].min() and
                np.linalg.norm(v[:,None]-v[None]*np.array([-1.,1.,1.]),axis=2).min(1).max()<TOL),i
    return {'world_sample_distance_m':gaps,'peak_longitudinal_kink_deg':metric,
            'full_width_symmetric_701_cells':len(symmetric)}


def check_upper_junctions():
    selected=[i for g in ('Bow Hull','Anchor Recesses','Deck Edges') for i in gs[g]
              if i in new and ps[i].get('id')=='701' and mesh[i][0][:,2].max()>52.9]
    moving={i for i,amount in b['upper_bow'] if i in ps}
    assert moving.issubset(selected)
    source_edges=[]
    final_edges=[]
    owners=[]
    for i in selected:
        v,f=mesh[i]
        w=nw[i][0]
        assert np.max(abs(v[:,1:]-w[:,1:]))<TOL
        ij=np.unique(np.sort(np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1),axis=0)
        source_edges.extend(v[ij])
        final_edges.extend(w[ij])
        owners.extend([i]*len(ij))
    ab=np.array(source_edges)
    cd=np.array(final_edges)
    owners=np.array(owners)
    d=ab[:,1]-ab[:,0]
    dd=np.sum(d*d,axis=1)
    gaps=[]
    for i in moving:
        for v,w in zip(mesh[i][0],nw[i][0]):
            nearby=np.flatnonzero((owners!=i)&(dd>1e-10)&
                        np.all(v>=ab.min(1)-.0002,axis=1)&np.all(v<=ab.max(1)+.0002,axis=1))
            u=np.clip(np.einsum('ij,ij->i',v-ab[nearby,0],d[nearby])/dd[nearby],0,1)
            close=np.linalg.norm(v-(ab[nearby,0]+u[:,None]*d[nearby]),axis=1)<.0002
            e=cd[nearby[close]]
            u=u[close,None]
            gaps.extend(np.linalg.norm(w-(e[:,0]+u*(e[:,1]-e[:,0])),axis=1))
    assert gaps and max(gaps)<=TOL,max(gaps,default=float('inf'))
    return {'comparisons':len(gaps),'max_world_distance_m':float(max(gaps))}


def check_upper():
    pieces=b['superstructures']
    aft=cat(new,pieces['aft_deckhouse'])[:,:,[1,0,2]]
    fore=cat(new,gs['Upper Screens'])[:,:,[1,0,2]]
    deck=cat(new,groups['Deck'])[:,:,[1,0,2]]
    checks={}
    def seated(ids,base,elevation):
        v=np.concatenate([nw[i][0] for i in ids])
        v=v[v[:,1]<5.] if elevation is None else v[abs(v[:,1]-elevation)<1e-6]
        assert len(v)>0
        dist=exterior(v[:,[0,2]],base,1)-v[:,1]
        assert np.isfinite(dist).all() and min(dist)>=-TOL,(ids,min(dist))
        return {'vertices':len(v),'min_engagement_m':float(dist.min())}
    for key,base,y in [('aft_deckhouse',deck,None),('aft_upper_shell',aft,5.951),
                       ('aft_cabin',aft,5.952),('fore_tower',fore,10.485)]:
        checks[key]=seated(pieces[key],base,y)
    for key,d in pieces['funnels'].items():
        checks[key]=seated(d['ids'],fore if key=='midfront3' else aft,d['seat'])
        cent=np.mean(d['mouth'],axis=0)
        taps=cent[[0,2]]+np.array([[x,z] for x in (-.25,0,.25) for z in (-.45,0,.45)])
        surface=cat(new,d['ids'])[:,:,[1,0,2]]
        hits=exterior(taps,surface,1)
        assert np.isfinite(hits).all() and hits.min()>8.9 and hits.max()<cent[1]-1.
        checks[key]['unobstructed_mouth_samples']=len(hits)
    return checks


def check():
    actual=A.digest(OUT)
    assert actual==b['output'] and A.digest(BASE)==b['input']
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    assert len(new)==b['parts'] and len(groups)==len(gs)==10 and set(groups)==set(gs)
    ids=[i for g in groups.values() for i in g]
    old_ids={i for group in gs.values() for i in group}
    assert len(ids)==len(set(ids)) and set(ids)<=new.keys()
    assert set(ps)-old_ids==new.keys()-set(ids)
    assert all(p.get('id')!='1669' and p.find('color').get('hex').upper() not in R.MARK for p in new.values())
    unchanged={'Hull Midbody','Deck','Stern Hull','Hull Fittings','Bow Anchors','Deck Edges','Shafts and Rudder'}
    for group in unchanged:
        assert groups[group]==gs[group]
        assert all(A.ET.tostring(new[i])==A.ET.tostring(ps[i]) for i in gs[group]),group
    assert all(A.ET.tostring(new[i])==A.ET.tostring(ps[i]) for i in gs['Upper Screens'])
    h=json.loads((A.D/'Verification.json').read_text('utf8'))
    collars={d['id'] for d in h['ducts'].values()}
    collars.update(i for d in h['ducts'].values() for end in d['collars'] for i in end['parts'])
    assert all(A.ET.tostring(new[i])==A.ET.tostring(ps[i]) for i in collars)
    custom=[i for i,p in new.items() if p.get('id')=='701']
    invalid=[]
    for i in custom:
        v,f=nw[i]
        if (v[:4,2].mean()<=v[4:,2].mean() or
            B.normal(v[N.F[:2]]).sum(0)[2]<=0 or N.volume(v,f)<=1e-9):
            invalid.append(i)
    assert not invalid,invalid
    shell=shell_meshes(new,groups)
    h['bow_panels']=[i for g in ('Bow Hull','Deck','Deck Edges','Anchor Recesses') for i in groups[g] if i in shell]
    h['stern_panels']=[i for i in groups['Stern Hull'] if i in shell]
    anchors={k:v.copy() for k,v in groups.items()}
    anchors['Bow Anchors'].extend(i for i in new if i not in anchors['Bow Anchors'] and new[i].get('id') in ('894','1194'))
    bores=duct_checks(new,h,shell,anchors)
    overlap=scan(new,groups)
    assert not any(overlap),overlap
    keys=('Bow Hull','Anchor Recesses')
    t0=cat(ps,[i for g in keys for i in gs[g]])
    t1=cat(new,[i for g in keys for i in groups[g]])
    report={
        'input_ship':str(LIVE),'input_sha256':b['input'],'input_parts':len(ps),
        'output_sha256':actual,'parts':len(new),'701_parts_verified':len(custom),
        'source_obj':str(A.OBJ),'source_obj_sha256':A.SOURCE_HASH,'source_scale':15,
        'world_snap_tolerance_m':TOL,'fore_axis':'+Z',
        'lower_bow':check_lower_bow(t0,t1),'upper_bow_existing_junctions':check_upper_junctions(),
        'upper_structure_seats_and_mouths':check_upper(),'anchor_bores':bores,
        'protected_groups':sorted(unchanged),'preserved_original_upper_parts':len(gs['Upper Screens']),
        'coplanar_deck_conflicts':0,'game_load_tested':False,
    }
    (D/'Verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('Passed',actual,len(new),f'{len(custom)} x 701')
    print('Bow',report['lower_bow']['world_sample_distance_m'],report['upper_bow_existing_junctions'])
    print('Seats',report['upper_structure_seats_and_mouths'])


if __name__=='__main__':
    check()
