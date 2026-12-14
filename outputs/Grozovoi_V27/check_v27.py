from build_v27 import *
from livery_v27 import model,raster,SCALE,Y1,Z0,H,W,SOURCE_TEX
from paint_v27 import shapes,paint_labels,NAVY

b=json.loads((D/'Build.json').read_text('utf8'))
_,new,ng=R.read(OUT)
geo={i:R.geom(e) for i,e in new.items()}

def tris(ids):
    return V.cat(new,ids)

def closest(a,b):
    d=np.linalg.norm(a[:,None]-b[None],axis=-1).min(1)
    return d[d<.001]

def inside(point,ts):
    h=N.ray_hits(point,[.34,.17,.92],ts)
    return len(h[np.r_[True,np.diff(h)>1.0e-6]])%2==1 if len(h) else False

def wind():
    assert len(b['ribs'])==43
    worst=0
    walls=[tris([i]) for i in v24['wind']['backing']]
    lips=tris([i for row in v25['wind'] for band in row for i in band])
    checked=0
    for rib in b['ribs']:
        rows=rib['ids']
        assert len(rows)==3
        for i,j in zip(rows,rows[1:]):
            d=closest(geo[i][0],geo[j][0])
            assert len(d)>=4,(i,j)
            worst=max(worst,float(d.max()))
        assert set(new[i].find('color').get('hex') for i in rows)=={PAINT}
        v=geo[rows[0]][0]
        root=v[abs(v[:,1]-10.455)<1e-6]
        assert any(inside(q+[0,.001,0],t) for q in root for t in walls),rib['source']
        q=np.concatenate([geo[i][0] for i in rows[1:]])
        assert sum(inside(point,lips) for point in q)>=2,rib['source']
        checked+=1
    return {'ribs':checked,'folds':2,'max_corner_gap_m':worst}

def gear_seats():
    support=tris(ng['Deck'])[:,:,[1,0,2]]
    result={}
    for key,data in b['gear']['items'].items():
        ids=data['parts']
        first=geo[ids[0]][0]
        p=first[abs(first[:,1]-first[:,1].min())<1e-6]
        target=exterior(p[:,[0,2]],support,1)
        assert np.isfinite(target).all() and np.min(target-p[:,1])>=-.001,(key,target-p[:,1])
        if key in ('bow2','bow3','rm254_anchor_capstan_stern_78'):
            assert all(new[i].get('id')=='0' for i in ids)
            for i,j in zip(ids,ids[1:]):
                assert abs(geo[i][0][:,1].max()-geo[j][0][:,1].min())<.001,key
        result[key]={'parts':len(ids),'heel_samples':len(p),'minimum_seating_m':float((target-p[:,1]).min())}
    return result

def livery():
    paint=b['paint']
    assert A.digest(SOURCE_TEX)==paint['texture_sha256']
    largest=0
    for i,parent in zip(paint['skin'],paint['substrate']):
        assert new[i].get('ignorePhysics')=='true'
        v=geo[i][0]
        assert v[:,1].min()>=.319-.000012
        assert all(k in parts for k in parent)
        d=A.H.distance(v,tris(parent))
        largest=max(largest,float(max(d)))
    assert largest<.0095,largest
    ix,t=model(new,ng)
    y=Y1-(np.arange(H)+.5)/SCALE
    z=Z0+(np.arange(W)+.5)/SCALE
    expected=(paint_labels(shapes())==1)&(z[None,:]<-59.8)&(y[:,None]>.42)
    nav=np.array([new[i].find('color').get('hex')==NAVY for i in ix])
    cov={}
    for sign in (1,-1):
        _,o,_=raster(t,sign)
        notice=expected&(o>=0)
        total=int(notice.sum())
        tinted=int(nav[o[notice]].sum())
        assert tinted/total>.995,(sign,tinted,total)
        cov[str(sign)]={'blue_pixels':tinted,'side_pixels':total}
    return {'recolored_existing':len(paint['recolored']),'additional_panels':len(paint['skin']),
            'camouflage_on_existing_panels':len(paint['solid_shade_panels']),
            'max_side_stack_distance_m':largest,'stern_marked_color':NAVY,'stern_roi':cov}

def verify():
    assert A.digest(LIVE)==A.digest(BASE)==SHA and A.digest(OUT)==b['output_hash']
    assert A.digest(PETRO)==b['gear']['ref_sha256'] and A.digest(A.OBJ)==A.SOURCE_HASH
    assert len(new)==b['count']==len(ET.parse(OUT).find('ship').findall('part')) and len(ng)==10
    assert new.keys()-parts.keys()=={int(i) for i in b['added']}
    assert parts.keys()-new.keys()=={int(i) for i in b['removed']}
    paint={int(i) for i in b['paint']['recolored']}
    for i,p in parts.items():
        if i not in new:
            assert i in v25['fore']['ribs']
        else:
            if i in paint:
                q=ET.fromstring(ET.tostring(new[i]))
                q.tail=new[i].tail
                q.find('color').set('hex',p.find('color').get('hex'))
                assert ET.tostring(q)==ET.tostring(p),i
            else:
                assert ET.tostring(new[i])==ET.tostring(p),i
    for g in ('Deck','Deck Edges','Bow Anchors','Shafts and Rudder'):
        assert groups[g]==ng[g]
        assert not set(groups[g])&paint
    assert all(p.get('id')!='1669' for p in new.values())
    verts=[i for i,p in new.items() if p.get('id')=='701']
    for i in verts:
        v,f=geo[i]
        assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1e-9,i
    report={'sha256':b['output_hash'],'input_sha256':SHA,'parts':len(new),'701_direction_verified':len(verts),
          'reference_obj_sha256':A.SOURCE_HASH,'reference_texture_sha256':A.digest(SOURCE_TEX),
          'reference_petro_sha256':b['gear']['ref_sha256'],'obj_scale':15,
          'wind_details':wind(),'deck_equipment':gear_seats(),'hull_livery':livery(),
          'game_load_tested':False}
    (D/'Verification.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    print('verified',report['wind_details'],report['hull_livery'],len(new))

if __name__=='__main__':
    verify()

