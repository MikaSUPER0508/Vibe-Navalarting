
from refit_v20 import *
from deck_overlap import scan
from verify_v19 import mesh, local_distance
from verify_v18 import duct_checks, shell_meshes
_,new,ng=R.read(MODEL)
b=json.loads((D/'Build.json').read_text('utf8'))
h=json.loads((A.D/'Verification.json').read_text('utf8'))

def cut_step(t, axis, level, samples, delta, sign):
    coords=[n for n in (1,2) if n!=axis]
    limits=(t[:,:,axis].min(1)<=level+2*delta)&(t[:,:,axis].max(1)>=level-2*delta)
    t=t[limits]
    q=np.zeros((len(samples),2))
    q[:,coords[0]-1]=samples
    q[:,axis-1]=level-delta
    a=exterior(q,t,sign)
    q[:,axis-1]=level+delta
    c=exterior(q,t,sign)
    valid=np.isfinite(a)&np.isfinite(c)
    e=abs(a[valid]-c[valid])
    return dict(total=len(samples),both=int(valid.sum()),max_x_step_m=float(e.max()),
                peak_sample=float(samples[valid][e.argmax()]))

def check():
    report=dict()
    t0=mesh(parts,sum((groups[g] for g in HULLS),[]))
    t1=mesh(new,sum((ng[g] for g in HULLS),[]))
    for ax,level,lim,name in [(2,53,(-4.3799,.124),'joint_to_midbody'),
                              (2,55.47,(-4.3799,.124),'blue_mid_joint'),
                              (2,58.4985,(-4.3799,.124),'blue_forward_joint')]:
        samples=np.linspace(*lim,601)
        report[name]={'before':cut_step(t0,ax,level,samples,1e-5,1)}
        for sign in (1,-1):
            rec=cut_step(t1,ax,level,samples,1e-5,sign)
            assert rec['max_x_step_m']<.001 and rec['both']==rec['total'],(name,sign,rec)
            report[name][str(sign)]=rec

    wl={}
    for y in (LOW,TOP,DARK_TOP):
        wl[str(y)]={}
        for sign in (1,-1):
            samples=np.linspace(-65.65,65.24,2001)
            rec=cut_step(t1,1,y,samples,1e-5,sign)
            assert rec['max_x_step_m']<.001,(y,sign,rec)
            wl[str(y)][str(sign)]=rec
    report['waterline_seams']=wl

    core=[]
    minforward=float('inf')
    n701=0
    for i,p in new.items():
        if p.get('id')!='701':
            continue
        n701+=1
        v,f=R.geom(p)
        abcd=N.F[:2]
        n0=B.normal(v[abcd]).sum(0)
        # F[0:2] is the A–D face as serialized in the ship.
        forward=float(v[:4,2].mean()-v[4:,2].mean())
        assert n0[2]>1e-12 and forward>0,(i,n0,forward)
        assert N.volume(v,f)>1.e-9,(i,N.volume(v,f))
        minforward=min(minforward,forward)
        if i in b['bow']['ids']:
            gap=float(np.linalg.norm(v[:,None]-v[None]*MIRROR,axis=2).min(1).max())
            assert gap<.001 and v[:,0].min()<0<v[:,0].max(),(i,gap)
            core.append([i,gap,float(N.volume(v,f))])
    assert len(core)==len(b['bow']['ids'])
    assert not any(p.get('id')=='1669' or p.find('color').get('hex','').upper() in R.MARK for p in new.values())
    report.update(forward_701=n701,min_forward_distance_m=minforward,
                  symmetric_bow_701=core,
                  input_sha256=A.digest(P),output_sha256=A.digest(MODEL),obj_sha256=A.digest(A.OBJ),
                  obj_scale=15,parts_before=len(parts),parts_after=len(new))

    rim=mesh(new,b['deck'])
    bdeck=mesh(new,[i for i in ng['Deck'] if i not in b['deck']])
    front=[]
    for j in range(2,len(BOW_RIM)):
        a,c=BOW_RIM[j-1:j+1]
        for sign in (1,-1):
            a1=np.array([a[1]*sign,a[2],a[0]])
            c1=np.array([c[1]*sign,c[2],c[0]])
            q=np.linspace(a1,c1,37)
            rg=local_distance(q,rim)
            dg=local_distance(q,bdeck)
            err=max(float(rg.max()),float(dg.max()))
            assert err<=.001,(j,sign,err)
            front.append(err)
    report['bow_deck_attachment_max_m']=max(front)
    rear=[]
    for sign in (1,-1):
        nd=np.asarray(b['stern']['green_outer'])*[sign,1,1]
        q=np.linspace(nd[0],nd[2],101)
        aft_deck=mesh(new,ng['Deck'])
        own=mesh(new,b['stern']['green_ids'])
        err=max(float(local_distance(q,aft_deck).max()),float(local_distance(q,own).max()))
        assert err<=.001,(sign,err)
        rear.append(err)
    report['green_deck_attachment_max_m']=max(rear)
    co,cross=scan(new,ng)
    assert not co and not cross,(co,cross)
    report['coplanar_deck_pairs']=len(co)
    report['crossing_deck_pairs']=len(cross)

    sm=shell_meshes(new,ng)
    canon=A.canonical
    g=deepcopy(ng)
    # The marked input contains one additional, ungrouped, native stowed
    # anchor. It remains byte-for-byte equivalent and is counted as an anchor
    # in the clear-bore calculation, exactly like the grouped native anchors.
    ung=[i for i,p in parts.items() if i not in membership and p.get('id') in ('894','1194')]
    assert all(canon(new[i])==canon(parts[i]) for i in ung)
    g['Bow Anchors']+=ung
    for entry in h['ducts'].values():
        keep=[entry['id']]+[i for c in entry['collars'] for i in c['parts']]
        assert all(canon(new[i])==canon(parts[i]) for i in keep)
    h['bow_panels']=[i for k in ('Bow Hull','Deck','Anchor Recesses') for i in ng[k] if i in sm]
    h['stern_panels']=[i for i in ng['Stern Hull'] if i in sm]
    report['bore']=duct_checks(new,h,sm,g)
    report['game_runtime_test']=False
    (D/'Verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print('passes',report['parts_after'],report['forward_701'],len(core))
    print('waterline',wl)
    print('decks',max(front),max(rear))
    print('bores',{k:e['blocked_by_ship_or_liner'] for k,e in report['bore'].items()})
if __name__=='__main__':check()

