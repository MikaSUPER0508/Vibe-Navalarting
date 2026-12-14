from build_v28 import *
from paint_v28 import NAVY
from funnels_v28 import RAKE,SLOPE,FLOOR,FLOOR_SLOPE
from verify_v18 import shell_meshes,duct_checks
from validate_v8 import exterior
from pathlib import Path

d=json.loads((D/'Build.json').read_text('utf8'))
_,parts,g=R.read(OUT)
world={i:R.geom(p) for i,p in parts.items()}

def tris(ids):
    return np.concatenate([world[i][0][world[i][1]] for i in ids])

def within(q,ids):
    for i in ids:
        v,f=world[i]
        if np.any(q<v.min(0)-1e-9) or np.any(q>v.max(0)+1e-9):continue
        h=N.ray_hits(q,[.89,.25,.35],v[f])
        if len(h) and len(h[np.r_[True,np.diff(h)>1e-7]])%2:
            return True
    return False

def funnel_open():
    result={}
    for key,item in d['funnels']['fittings'].items():
        assert len(item['bars'])==8 and len(item['baffles'])==5
        for steel in item['bar_seats']:
            k=steel['id']
            assert parts[k].get('id')=='0'
            for q in steel['wall_endpoints']:
                assert within(np.asarray(q),item['funnel_wall_ids']),(key,k,q)
        for q in item['wall_vertices']:
            assert within(np.asarray(q),item['funnel_wall_ids']),(key,'divider seat',q)
        full=tris([*item['bars'],*item['baffles'],*item['funnel_wall_ids'],*item['recess_floor']])
        cz=item['cowl_axis_at_y6']
        u=full[:,:,2]+RAKE*(full[:,:,1]-6.)-cz
        sheared=np.stack([full[:,:,0],full[:,:,1]-FLOOR_SLOPE*u,u],axis=-1)
        clear=[]
        for side in (-1,1):
            for ul,uh in [(-1.63,-1.04),(-.57,.65),(1.14,1.66)]:
                tests=0
                for x in side*np.array([.35,.50,.68,.81]):
                    for u0 in np.linspace(ul,uh,11):
                        h=N.ray_hits([x,13.22,u0],[0,-1.,0],sheared)
                        top=13.22-min(h,default=np.inf)
                        tests+=abs(top-FLOOR)<=.002
                assert tests>=25,(key,side,ul,tests)
                clear.append(int(tests))
        result[key]={'frames_and_bars':len(item['bars']),'baffles':len(item['baffles']),
                     'open_cells':len(clear),'unobstructed_probes_by_cell':clear}
    return result

def anchor():
    h=json.loads((A.D/'Verification.json').read_text('utf8'))
    record=d['anchor_paint']
    ids=set(sum((record[k] for k in ('tubes','collars','pocket_panels')),[]))
    assert len(record['tubes'])==3
    assert all(parts[i].find('color').get('hex')==NAVY for i in ids)
    m=shell_meshes(parts,g)
    h['bow_panels']=[i for k in ('Bow Hull','Deck','Deck Edges','Anchor Recesses') for i in g[k] if i in m and i in prior]
    h['stern_panels']=[i for i in g['Stern Hull'] if i in m]
    ag={k:v.copy() for k,v in g.items()}
    ag['Bow Anchors'].extend(i for i in parts if i not in ag['Bow Anchors'] and parts[i].get('id') in ('894','1194'))
    bores=duct_checks(parts,h,m,ag)
    return {'parts_recolored':len(ids),'blue':NAVY,'bores':bores}

def rail_samples(mesh):
    v=mesh[0]
    assert len(v)==48
    a,b=v[:24].mean(0),v[24:].mean(0)
    n=max(3,int(np.ceil(np.linalg.norm(a-b)/.16)))
    return np.linspace(a,b,n)

def railing():
    wall=tris([i for i in groups[GROUP] if i in prior]+groups['Hull Fittings'])
    main=tris(groups['Deck'])[:,:,[1,0,2]]
    aft=tris(T.v26['aft']['floor'])[:,:,[1,0,2]]
    joints=0
    min_gap=np.inf
    main_count=0
    upper_count=0
    for run in d['rails']:
        post_ids=run['post_ids']
        rail_ids=run['rails']
        for i in post_ids+rail_ids:
            assert parts[i].get('id')=='0'
        bottom=np.array([world[i][0][world[i][0][:,1].argmin(),1] for i in post_ids])
        feet=np.array(run['foot'])
        q=main if run['support']=='Deck Edges' else aft
        top=exterior(feet[:,[0,2]],q,1.)
        assert np.max(abs(top-feet[:,1]))<.001
        assert np.min(top-bottom)>.012
        width=np.array(run['route'])
        logs=[rail_samples(world[i]) for i in post_ids+rail_ids]
        points=np.concatenate(logs)
        lo,hi=points.min(0)-.15,points.max(0)+.15
        solid=wall[np.all((wall.min(1)<=hi)&(wall.max(1)>=lo),axis=1)]
        if len(solid):
            # The aft overlays are ornamental and the railing only goes atop
            # a real floor; structure touching the foundation is expected.
            clear=(points[:,1]>top.min()+.025)
            probe=points[clear]
            keep=(probe[:,1]>5.989) if run['support']==GROUP else np.ones(len(probe),dtype=bool)
            probe=probe[keep]
            if len(probe):
                gap=min(float(A.H.distance(probe[j:j+128],solid).min()) for j in range(0,len(probe),128))
                min_gap=min(min_gap,gap)
                assert gap>.032,(run['span'],run['side'],gap)
        if run['support']==GROUP:
            assert run['span'][1]<-28.8
            upper_count+=len(post_ids)+len(rail_ids)
        else:
            assert run['span'][1]<14.87 or run['span'][0]>25.87
            main_count+=len(post_ids)+len(rail_ids)
        for y in run['levels']:
            probes=feet.copy()
            probes[:,1]+=y
            a=width[:-1]+[0,y,0]
            b=width[1:]+[0,y,0]
            delta=b-a
            w=np.clip(np.einsum('ijk,jk->ij',probes[:,None]-a,delta)/np.sum(delta*delta,axis=1),0.,1.)
            dd=np.linalg.norm(probes[:,None]-(a+w[...,None]*delta),axis=-1).min(1)
            assert dd.max()<.018
            joints+=len(dd)
    return {'main_deck_parts':main_count,'upper_platform_parts':upper_count,
            'post_intersections':joints,'minimum_obstruction_axis_distance_m':min_gap}

def paint_check():
    report=d['upper_paint']
    shade={int(i) for i in report['painted']}
    skips=set(report['skipped_platform_shields'])
    assert skips and not shade&skips
    assert all(ET.tostring(parts[i])==ET.tostring(prior[i]) for i in skips|set(groups['Deck']))
    max_gap=0.
    for q in report['color_panels']:
        i=q['id']
        assert parts[i].get('ignorePhysics')=='true'
        assert set(q['backing'])<=shade
        dd=A.H.distance(world[i][0],tris(q['backing']))
        max_gap=max(max_gap,float(dd.max()))
    assert max_gap<.0065,max_gap
    return {'existing_parts_tinted':len(shade),'fitted_color_shapes':len(report['color_panels']),
            'skipped_segmented_screens':len(skips),'maximum_side_coating_distance_m':max_gap}

def verify():
    assert A.digest(BASE)==A.digest(LIVE)==SHA
    assert A.digest(OUT)==d['output_hash'] and A.digest(SOURCE_TEX)==d['texture_hash']
    assert len(parts)==d['parts']==len(ET.parse(OUT).find('ship').findall('part')) and len(g)==10
    assert parts.keys()-prior.keys()=={int(i) for i in d['added']}
    assert prior.keys()<=parts.keys()
    updates={int(i) for i in d['changed']}
    for i,p in prior.items():
        if i not in updates:
            assert ET.tostring(parts[i])==ET.tostring(p),i
        else:
            copy=ET.fromstring(ET.tostring(parts[i]))
            copy.tail=parts[i].tail
            copy.find('color').set('hex',p.find('color').get('hex'))
            assert ET.tostring(copy)==ET.tostring(p),i
    custom=[i for i in parts if parts[i].get('id')=='701']
    for i in custom:
        v,f=world[i]
        assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1e-9,i

    qa={'input_sha256':SHA,'sha256':d['output_hash'],'parts':len(parts),'native_701_verified':len(custom),
        'obj_sha256':A.SOURCE_HASH,'source_scale':15,'texture_sha256':d['texture_hash'],
        'petro_sha256':d['funnels']['reference_hash'],'funnel_work':funnel_open(),
        'anchors':anchor(),'rails':railing(),'coating':paint_check(),'in_game_checked':False}
    (D/'Verification.json').write_text(json.dumps(qa,ensure_ascii=False,indent=2),encoding='utf8')
    print('Verified',qa['parts'],qa['funnel_work'],qa['rails'],qa['coating'],flush=True)

if __name__=='__main__':
    verify()

