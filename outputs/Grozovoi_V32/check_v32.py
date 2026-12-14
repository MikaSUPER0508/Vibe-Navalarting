from build_v32 import *
from hydro_v32 import report,stats
from weapons_v32 import STOCK
from build_v31 import N

S.STOCK.update({k[1:]:(STOCK[k],STOCK['f'+k[1:]]) for k in STOCK.files if k.startswith('v')})
before_ship,before,oldgroups=R.read(BASE)
mid_ship,mid,midgroups=R.read(INTERMEDIATE)
ship,parts,final_groups=R.read(MODEL)
data=json.loads((D/'Geometry.json').read_text('utf-8'))
hydro=json.loads((D/'Hydrostatics.json').read_text('utf-8'))
tuned=set(hydro['tuned_part_ids'])


def triangles(selection):
    return np.concatenate([v[f] for i in selection for v,f in [S.actual(parts[i])]])


def platform_checks():
    records=[]
    external=[j for key in ('Deck','Upper Screens','Deck Edges') for j in final_groups[key]
              if j in before and parts[j].get('id') in ('0','701')]
    context=triangles(external+data['support_ids'])
    for p,method in zip(data['platforms'], PLATFORMS):
        source,height=method[:2]
        target=p['y']
        t=triangles(p['ids'])
        floor=t[np.all(abs(t[:,:,1]-target)<1e-5,axis=1)]
        assert len(floor)>0
        goal=top_faces(source,height).copy()
        goal[:,:,1]=target
        # Test the exposed top, including centre and side points of every
        # source triangle, against the generated plate surfaces.
        pts=np.unique(np.vstack((goal.reshape(-1,3),goal.mean(1),
                   ((goal+np.roll(goal,-1,axis=1))*.5).reshape(-1,3))).round(7),axis=0)
        ds=A.H.distance(pts,floor)
        assert ds.max()<.0011,(p['role'],ds.max())
        context_lo,context_hi=context.min(1),context.max(1)
        lo,hi=t.min((0,1)),t.max((0,1))
        support=context[np.all((context_lo<=hi+.18)&(context_hi>=lo-.18),axis=1)]
        probes=np.unique(np.vstack((t.reshape(-1,3),t.mean(1))).round(5),axis=0)
        connection=float(A.H.distance(probes,support).min()) if len(support) else None
        records.append({'name':p['role'],'top_surface_max_reference_error_m':float(ds.max()),
                        'nearest_old_or_support_sample_m':connection})
        print(p['role'],float(ds.max()),connection,flush=True)
    return records


def weapon_checks():
    fit=[]
    mount_ids={x['id'] for x in data['weapons']}
    assert len(mount_ids)==9
    new={i:parts[i] for i in mount_ids}
    for w in data['weapons']:
        p=new[w['id']]
        src=before[w['template']]
        assert p.get('id')==src.get('id')==w['code']
        assert {k:v for k,v in p.attrib.items() if k!='instanceId'} == {
            k:v for k,v in src.attrib.items() if k!='instanceId'}
        for tag in p:
            if tag.tag not in ('position','rotation'):
                assert ET.tostring(tag)==ET.tostring(src.find(tag.tag))
        a=N.rotation(p.find('rotation'))
        scale=np.array([float(p.find('scale').get(c)) for c in 'xyz'])
        pos=np.array([float(p.find('position').get(c)) for c in 'xyz'])
        mount=(np.array(w['local_bottom_center'])*scale) @ a.T +pos
        seat=np.array(w['seat'])
        assert np.max(abs(mount-(seat-[0,.002,0])))<.0001
        assert np.linalg.norm(mount[[0,2]]-np.array(w['mount'])[[0,2]])<.0001
        if w.get('pad_id') is not None:
            rendered=N.mesh(parts[w['pad_id']])[0]
            assert abs(rendered[:,1].max()-seat[1])<.00002
            assert np.max(abs((rendered.max(0)+rendered.min(0))[[0,2]]*.5-seat[[0,2]]))<.0001
        fit.append({'id':w['id'],'source':w['source'],'seat':seat.tolist(),'yaw':w['yaw'],
                    'mount_xz_error_m':float(np.linalg.norm(mount[[0,2]]-seat[[0,2]]))})
    return fit


def equipment_seats():
    # Verify cylindrical collars actually meet the plates, even where the
    # mast sits far from every planar triangle's centroid and vertices.
    cases={r['role']:r for r in data['platforms']}
    keys=('Lower foremast platform','Upper foremast platform','Lower aft mast platform',
          'Upper aft mast platform','Foreship access landing','Foreship access landing')
    seats=[]
    for name,i in zip(keys,data['support_ids'][-6:]):
        v,f=N.mesh(parts[i])
        record=cases[name]
        platform=triangles(record['ids'])[:,:,[1,0,2]]
        roof=v[24:] if v[24:,1].mean()>v[:24,1].mean() else v[:24]
        sample=np.vstack((roof,roof.mean(0),.6*roof+.4*roof.mean(0)))
        y=exterior(sample[:,[0,2]],platform,1.)
        qualifies=np.abs(y-record['y'])<.0001
        assert np.count_nonzero(qualifies)>0,(name,roof.mean(0))
        lower=record['y']-(.05 if name=='Foreship access landing' else .10)
        assert (sample[qualifies,1]>lower+.003).all()
        seats.append({'name':name,'part':i,'plate_probe_hits':int(qualifies.sum())})
    return seats


def railing_checks():
    from check_v29 import level_pair
    contacts=[]
    for r in data['platform_rails']:
        plate=next(p for p in data['platforms'] if p['source']==r['platform'])
        deck=triangles(plate['ids'])[:,:,[1,0,2]]
        error=0
        for left,right in zip(r['ids'],r['ids'][1:]):
            a,b=parts[left],parts[right]
            error=max(error,float(np.linalg.norm(level_pair(a,1)[0]-level_pair(b,-1)[0])))
        assert error<.001
        for i in r['ids']:
            v,f=S.actual(parts[i])
            native=STOCK['v'+parts[i].get('id')]
            foot=v[abs(native[:,1])<1e-5]
            support=exterior(foot[:,[0,2]],deck,1.)
            assert np.all(abs(support-foot[:,1]-.023)<.00012),i
        contacts.append({'source':r['source'],'parts':len(r['ids']),'max_joint_error_m':error})
    return contacts

def check():
    assert S.digest(BASE)==data['input_sha256']==hydro['source_sha256']
    assert S.digest(MODEL)==hydro['sha256'] and S.digest(INTERMEDIATE)==data['build_sha256']
    assert S.digest(BASE)==S.digest(PATH)
    assert before.keys()<=parts.keys() and parts.keys()-before.keys()=={int(i) for i in data['added']}
    updates={int(i) for i in data['weapon_templates_adjusted']}
    untouched=before.keys()-tuned-updates
    for i in untouched:
        assert ET.tostring(parts[i])==ET.tostring(before[i]),i
    for i in (parts.keys()-tuned):
        assert ET.tostring(parts[i])==ET.tostring(mid[i]),i
    max_drift=0.
    for i in tuned:
        old=before[i]
        p=parts[i]
        a,b=N.mesh(old)[0],N.mesh(p)[0]
        max_drift=max(max_drift,float(abs(a-b).max()))
        va=stats(old)[1]
        vb=stats(p)[1]
        assert abs(va-vb)<.0015
        for node in p:
            if node.tag not in ('position','vertexData','armor'):
                assert ET.tostring(node)==ET.tostring(old.find(node.tag))
    assert max_drift<.0001
    n701=0
    for i,p in parts.items():
        if p.get('id')=='701':
            v,f=N.mesh(p); n701+=1
            from build_v29 import B
            assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0,i
    assert final_groups==midgroups
    result={'sha256':S.digest(MODEL),'total_parts':len(parts),'geometry_unchanged_hull_parts':len(tuned),
            'maximum_hull_vertex_drift_m':max_drift,'ABCD_701_forward':n701,
            'platforms':platform_checks(),'landings_and_collars':equipment_seats(),
            'platform_rails':railing_checks(),'weapon_positions':weapon_checks(),
            'physics':report(parts),'in_game_checked':False}
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(result['total_parts'],result['maximum_hull_vertex_drift_m'],result['physics'],flush=True)


if __name__=='__main__':check()


