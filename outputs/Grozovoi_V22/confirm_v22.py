
from verify_v22 import *
from decks_v22 import AFT_PLATES, AFT_RIB

def report():
    assert A.digest(BASE)==A.digest(LIVE)==job['input']
    assert A.digest(OUT)==job['output']
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    assert all(set(ids)<=set(nw) for ids in ng.values())
    for ids in marks.values():
        assert not set(ids)&set(nw)
    assert not set(AFT_RIB)&set(nw)
    assert not any(p.find('color').get('hex').upper() in R.MARK for p in nw.values())
    assert not any(p.get('id')=='1669' for p in nw.values())
    protected=set(gs['Shafts and Rudder']+gs['Bow Anchors']+[i for i in ps if i not in gmem])
    for e in L.ARMOR_DOC['ducts'].values():
        protected.update([e['id']]+[i for r in e['collars'] for i in r['parts']])
    assert all(A.canonical(nw[i])==A.canonical(ps[i]) for i in protected)
    assert 3597 not in nw
    directions=[]
    for i,p in nw.items():
        if p.get('id')!='701':
            continue
        v,f=v1[i]
        fwd=float(v[:4,2].mean()-v[4:,2].mean())
        assert fwd>0 and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1.e-9,i
        directions.append(fwd)

    keel=job['keel']
    eligible=set(keel['new']+keel['border'])
    volumes=[float(N.volume(*v1[i])) for i in eligible]
    for i in keel['new']:
        v,f=v1[i]
        d=np.linalg.norm(v[:,None]-v[None]*Q.MIRROR,axis=2).min(1).max()
        assert d<.001 and min(v[:,0])<0<max(v[:,0]),i
    t=surfaces(nw,ng,('Stern Hull',))
    checked={}
    y=np.linspace(-3.25,.12499,521)
    for z in (ZA,-63.8985,-62.5,-60.7125,-58.4985,-55.5,ZB):
        for sign in (-1,1):
            e=steps(t,z,y,sign)
            assert e[1]<.001 and e[3]==0,(z,sign,e)
            checked[f'{z}/{sign}']=e[1]
    zz=np.linspace(ZA+.00003,ZB-.00003,1601)
    tor=t[(t[:,:,2].max(1)>=ZA)&(t[:,:,2].min(1)<=ZB)&
          (t[:,:,1].max(1)>=YTOP-.0001)&(t[:,:,1].min(1)<=YTOP+.0001)]
    water=[]
    for sign in (1,-1):
        a,b=[exterior(np.c_[np.full(len(zz),YTOP+off),zz],tor,sign) for off in (-1e-5,1e-5)]
        assert np.isfinite(a).all() and np.isfinite(b).all()
        water.append(float(abs(a-b).max()))
    assert max(water)<.001
    co,cr=scan(nw,ng)
    assert not co and not cr,(co,cr)
    frame_info=job['bow_deck']['frames']
    full=surfaces(nw,ng,('Deck','Deck Edges'))[:,:,[1,0,2]]
    qedge=cat(nw,job['bow_deck']['perimeter'])
    qdeck=cat(nw,job['bow_deck']['deck']+job['bow_deck']['pipe_wings'])
    seam=[]
    side=cat(nw,ng['Bow Hull']+[i for i in ng['Anchor Recesses'] if v1[i][0][:,2].min()>51.])
    heel=[]
    for a,b in zip(frame_info,frame_info[1:]):
        if a['z']>=68.3025:
            continue
        for sign in (1,-1):
            p=np.array([[sign*r['inner'],r['iy'],r['z']] for r in (a,b)])
            e=np.linspace(p[0],p[1],71)
            seam.append(max(float(local_distance(e,qedge).max()),float(local_distance(e,qdeck).max())))
            foot=np.array([[sign*r['outer'],r['foot'],r['z']] for r in (a,b)])
            e=np.linspace(foot[0],foot[1],71)
            heel.append(max(float(local_distance(e,qedge).max()),float(local_distance(e,side).max())))
    assert max(seam)<.001 and max(heel)<.001,(max(seam),max(heel))
    dy=[]
    for r in frame_info[:-1]:
        x=r['outer']
        k=steps(full,r['z'],np.linspace(-x+.0002,x-.0002,301),1)
        assert k[0]==301 and k[1]<.001,k
        dy.append(k[1])
    aft=surfaces(nw,ng,('Deck','Stern Hull'))[:,:,[1,0,2]]
    base=surfaces(ps,gs,('Deck','Deck Edges','Stern Hull'))[:,:,[1,0,2]]
    misses=0
    ts=np.array([-52.,-55.5,-58.4985,-64.9995,-66.3525,-66.807,-67.128,-67.251])
    for z in ts:
        x=np.linspace(-6.01,6.01,577)
        pts=np.c_[x,np.full(len(x),z)]
        a,b=[exterior(pts,v,1) for v in (base,aft)]
        misses+=int(((a>3.2)&(b<3.2)).sum())
    assert not misses,misses
    m=shell_meshes(nw,ng)
    h=json.loads((A.D/'Verification.json').read_text('utf8'))
    h['bow_panels']=[i for k in ('Bow Hull','Deck','Deck Edges','Anchor Recesses') for i in ng[k] if i in m]
    h['stern_panels']=[i for i in ng['Stern Hull'] if i in m]
    gg={k:list(v) for k,v in ng.items()}
    gg['Bow Anchors'] += [i for i,p in nw.items() if i not in ng['Bow Anchors'] and p.get('id') in ('894','1194')]
    bores=duct_checks(nw,h,m,gg)
    result=dict(input_sha256=A.digest(BASE),output_sha256=A.digest(OUT),obj_sha256=A.SOURCE_HASH,obj_scale=15,
        original_parts=len(ps),final_parts=len(nw),native_701=len(directions),min_701_forward_m=min(directions),
        stern_deck_spans=len(AFT_PLATES),separate_stern_edge_parts_absorbed=len(AFT_RIB),
        bow_original_parts=len(job['bow_deck']['removed']),
        bow_rebuilt_parts=len(job['bow_deck']['deck']+job['bow_deck']['pipe_wings']+job['bow_deck']['perimeter']),
        keel_parts_removed=len(keel['removed']),keel_full_width_parts=len(keel['new']),
        keel_neighbouring_sections_retained=len(keel['border']),keel_min_new_volume_m3=min(volumes),
        red_and_green_removed=keel['marked_removed'],maximum_keel_frame_step_m=max(checked.values()),
        maximum_keel_waterline_step_m=max(water),maximum_bow_deck_station_step_m=max(dy),
        maximum_deck_to_perimeter_m=max(seam),maximum_perimeter_to_shell_m=max(heel),
        stern_deck_roof_coverage_misses=misses,coincident_deck_pairs=len(co),crossing_deck_pairs=len(cr),
        bores=bores,game_loading_checked=False)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print('verified',len(nw),len(directions),'aft',len(AFT_RIB),'keel',len(keel['new']),len(keel['border']))
    print('seams',max(checked.values()),max(water),max(dy),max(seam),max(heel),'min volume',min(volumes))
    print('bores',{k:e['blocked_by_ship_or_liner'] for k,e in bores.items()})
if __name__=='__main__':report()

