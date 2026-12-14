from build_v8 import *
from measure_joins import plant, closest, samples
from review_v8 import anchor_qa

def canonical(part):
    ans=copy.deepcopy(part)
    for n in ans.iter():
        if n.text is not None and not n.text.strip():n.text=None
        if n.tail is not None and not n.tail.strip():n.tail=None
    return ET.tostring(ans,encoding='utf-8')

def read(path):
    s=ET.parse(path).getroot().find('ship')
    pp=s.findall('part')
    mp={int(p.get('instanceId')):p for p in pp}
    assert len(mp)==len(pp)
    return s,mp,group_ids(s)

def seam_report(parts,base,build):
    info=build['details']
    new=[parts[int(i)] for i in build['added']]
    all_parts=[p for p in parts.values() if p.get('id') in ('0','701')]
    old=[p for i,p in parts.items() if i in base and p.get('id') in ('0','701')]
    b=np.array(info['bow_rows'])
    bowband=b[:,-1,:]
    bowband=bowband[bowband[:,2]>=58.25-.00004]
    stern=info['stern_rows']
    cases=[('aft_to_retained_hull',2,-52.,stern[0],new,old),
           ('aft_to_transom',2,-64.24,stern[-1],old,new),
           ('bow_to_retained_hull',2,56.7,SAVED['side20'],old,all_parts),
           ('bow_to_anchor_band',1,2.6,bowband,new,old)]
    for row in stern[1:-1]:
        cases.append((f'aft_frame_{row[0][2]:g}',2,row[0][2],row,new,new))
    result={}
    for name,axis,position,r,left,right in cases:
        q=samples(np.array(r),.052)
        q=np.r_[q,q*[-1,1,1]]
        left=plant(left,axis,position,True)
        right=plant(right,axis,position,False)
        a,b=closest(q,left),closest(q,right)
        e=np.maximum(a,b)
        result[name]=dict(samples=len(q),max_reference_to_join_mm=float(e.max()*1000),
                          left_max_mm=float(a.max()*1000),right_max_mm=float(b.max()*1000))
        print(name,result[name],flush=True)
    return result

def endpoint_ring(part,z):
    v,_=actual(part)
    return min((v[:24],v[24:]),key=lambda a:abs(a[:,2].mean()-z))

def bearing_points(p):
    v,_=actual(p)
    return v.reshape(2,24,3)

def shaft_report(parts, build):
    q=[]
    for ids,nodes in build['details']['shaft_stations']:
        for i,(a,b) in enumerate(zip(ids,ids[1:])):
            c=nodes[i+1][0]
            left=endpoint_ring(parts[a],c[2])
            right=endpoint_ring(parts[b],c[2])
            d=np.linalg.norm(left[:,None]-right[None],axis=2)
            q.append(dict(parts=[a,b],point_gap_mm=float(max(d.min(0).max(),d.min(1).max())*1000)))
        x=np.sign(actual(parts[ids[-1]])[0][:,0].mean())
        (ring,r)=shaft_rings()[-1]
        rt=endpoint_ring(parts[ids[-1]],ring[2])
        expected=ring*[x,1,1]
        radius=np.mean(np.linalg.norm(rt-rt.mean(0),axis=1))
        q.append(dict(parts=[ids[-1]],terminal_center_error_mm=float(np.linalg.norm(rt.mean(0)-expected)*1000),
                      terminal_radius_error_mm=float(abs(radius-r)*1000)))
    return q

def exterior(pts,tri,side):
    yz=tri[:,:,1:]
    lower,upper=yz.min(1),yz.max(1)
    origin=yz[:,0]
    a,b=yz[:,1]-origin,yz[:,2]-origin
    det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    mask=abs(det)>1e-10
    origin,a,b,det=origin[mask],a[mask],b[mask],det[mask]
    x=tri[mask,:,0]*side
    px,py=pts[:,0,None]-origin[None,:,0],pts[:,1,None]-origin[None,:,1]
    u=(px*b[:,1]-py*b[:,0])/det
    v=(a[:,0]*py-a[:,1]*px)/det
    present=(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)
    value=x[:,0]+u*(x[:,1]-x[:,0])+v*(x[:,2]-x[:,0])
    return np.where(present,value,-np.inf).max(1)

def triangles(parts,ids):
    return np.concatenate([v[f] for v,f in [actual(parts[i]) for i in ids]])

def screen_qa(parts,groups):
    frame=np.array([SAVED[f'side{i}'][-1] for i in range(8,12)])
    wall=np.array([[6.699,3.4785,14.8665],[6.6975,3.4785,19.5015],
                   [6.6375,3.5565,22.2328],[6.651,3.5565,24.528]])
    local=lambda i: np.ptp(actual(parts[i])[0][:,2]) >0 and actual(parts[i])[0][:,2].max()>14.8664 and actual(parts[i])[0][:,2].min()<24.5281
    zs=np.linspace(14.870,24.523,161)
    pts=np.array([[vec2(frame,z)[1]*(1-t)+t*vec2(wall,z)[1],z] for z in zs for t in [.06,.21,.37,.51,.68,.81,.95]])
    skins=[i for g in ('Hull Midbody','Upper Screens') for i in groups[g] if local(i)]
    decks=[i for g in ('Deck','Deck Edges') for i in groups[g] if local(i)]
    shell=triangles(parts,skins)
    deck=triangles(parts,decks)
    result={}
    for s in (-1,1):
        shell_x=exterior(pts,shell,s)
        floor_x=exterior(pts,deck,s)
        near= shell_x>5.9
        both=near&(floor_x>5.9)
        excess=(floor_x[both]-shell_x[both])*1000
        result[str(s)]=dict(sampled=len(pts),screens_hit=int(near.sum()),deck_and_screen=int(both.sum()),
                            maximum_deck_outside_mm=float(excess.max()),
                            deck_outside_1mm=int(np.sum(excess>1.0)))
    return result

def validate():
    s0,a,g0=read(INPUT)
    s1,b,g1=read(MODEL)
    data=json.loads((D/'build_v8.json').read_text('utf-8'))
    assert digest(INPUT)==data['source_sha256']
    assert digest(MODEL)==data['output_sha256']
    retained=set(a)-{int(i) for i in data['removed']}-{int(i) for i in data['changed']}
    assert all(canonical(a[i])==canonical(b[i]) for i in retained)
    all_ids=[i for group in g1.values() for i in group]
    assert len(all_ids)==len(set(all_ids)) and set(all_ids)==set(b)
    assert all(int(g.get('primary')) in g1[g.get('name')] for g in s1.findall('./partGroups/group'))
    mins=[]
    vols=[]
    fail=[]
    folded=[]
    for i,p in b.items():
        v,f=actual(p)
        if p.get('id') in ('0','701'):
            volume=N.volume(v,f)
            assert volume>1e-9 and np.isfinite(v).all(),(i,volume)
            vols.append(float(volume))
        if p.get('id')!='701':
            continue
        forward=v[:4,2].mean()-v[4:,2].mean()
        nv=B.normal(v[N.F[:2]]).sum(0)[2]
        mins.append(float(forward))
        if min(forward,nv)<=0:
            fail.append(i)
        if B.jacobian_min(v[:4],v[4:]) < -1e-8:
            folded.append(i)
    assert not fail,fail
    assert not folded,folded
    seams=seam_report(b,a,data)
    shafts=shaft_report(b,data)
    before_screen=screen_qa(a,g0)
    after_screen=screen_qa(b,g1)
    print('Screen floor projection in mm',before_screen,after_screen,flush=True)
    print('Shafts',shafts,flush=True)
    anchors=anchor_qa()
    print('Anchor silhouettes',anchors,flush=True)
    upper=D.parents[1]/'outputs'/'雷暴_第一阶段_修订'
    others=sum(len(ET.parse(upper/name).findall('./ship/part')) for name in ['雷暴_上层建筑毛胚-.na','雷暴_烟囱.na'])
    payload=dict(source_sha256=digest(INPUT),save_sha256=digest(MODEL),obj_sha256=data['source_obj_sha256'],
        model_origin='V4 attachment',parts=len(b),assembly_parts=len(b)+others,types=Counter(p.get('id') for p in b.values()),
        preserved_v4_parts=len(retained),abcd_minimum_forward_difference_m=min(mins),min_native_volume_m3=min(vols),
        checked_701=len(mins),folded_701=folded,world_space_tolerance_mm=1,
        seams=seams,shafts=shafts,anchor_silhouettes=anchors,
        screen_floor_projection_v4=before_screen,screen_floor_projection_v8=after_screen,
        in_game_tested=False)
    (OUT/'Grozovoi_V8_Verification.json').write_text(json.dumps(payload,indent=2),encoding='utf-8')
    assert all(r['max_reference_to_join_mm']<=1. for r in seams.values()),seams
    assert all(r.get('point_gap_mm',0.)<=1. for r in shafts),shafts
    assert all(row['deck_outside_1mm']==0 for row in after_screen.values()),after_screen
    return payload

if __name__=='__main__':
    validate()

