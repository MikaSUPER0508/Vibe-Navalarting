from build_v24 import *

TOL=.001
data=json.loads((D/'Build.json').read_text('utf8'))
_,parts,groups=R.read(OUT)
last={i:R.geom(p) for i,p in parts.items()}

def triangles(ids):
    return np.concatenate([last[i][0][last[i][1]] for i in ids])

def coords(ids):
    return np.unique(np.concatenate([last[i][0] for i in ids]).round(7),axis=0)

def distinct(hits):
    return hits[np.r_[True,np.diff(hits)>1e-5]] if len(hits) else hits

def inside(pt,mesh):
    return len(distinct(N.ray_hits(pt,[.231,.924,.303],mesh)))%2==1

def within_any(pt,ids):
    return any(inside(pt,triangles([i])) for i in ids)

def edge_gap(a,b):
    aa,bb=coords(a),coords(b)
    d=np.linalg.norm(aa[:,None]-bb[None],axis=2).min(1)
    joined=d[d<TOL]
    assert len(joined)>=4,(a,b,len(joined))
    return float(joined.max())

def wind_checks():
    wind=data['wind']
    folds,shelf,ribs=wind['folds'],wind['shelf'],wind['ribs']
    all_fold=[i for row in folds for band in row for i in band]
    wind_ids=[*all_fold,*[i for row in shelf for i in row],*ribs,*wind['backing'],
              *data['aft_gussets'],*old_build['superstructures']['aft_upper_shell']]
    assert {parts[i].find('color').get('hex') for i in wind_ids}=={PAINT}
    assert len(shelf)==len(folds)==15 and all(len(row)==3 for row in folds)
    assert all(len(band)==1 for row in folds for band in row)
    assert all(len(row)==1 for row in shelf)
    seams=[edge_gap(a,b) for row in folds for a,b in zip(row,row[1:])]
    seams.extend(edge_gap(a,b) for ra,rb in zip(folds,folds[1:]) for a,b in zip(ra,rb))
    seams.extend(edge_gap(a,b) for a,b in zip(shelf,shelf[1:]))

    ledge=triangles([i for row in shelf for i in row])
    shield=triangles(wind['backing'])
    inner=np.array(wind['shelf_inner']);outer=np.array(wind['shelf_outer'])
    probes=0
    for k in range(len(shelf)):
        for f in (.12,.25,.39,.53,.68,.83,.92):
            a,b=[arr[k]+f*(arr[k+1]-arr[k]) for arr in (inner,outer)]
            q=(a+b)*.5
            hit=distinct(N.ray_hits(xyz(q,10.66),[0.,-1.,0.],ledge))
            assert len(hit)==2,(k,f,hit)
            assert np.max(abs((10.66-hit)-[10.506,10.450]))<=TOL,(k,f,hit)
            probes+=1
    attached=0
    for row in wind['rib_joints']:
        rib=triangles(row['ids'])
        k=row['run']
        for key,seat in [('base',triangles(shelf[k])),('outer_tip',triangles(folds[k][0]))]:
            pt=np.array(row[key])
            assert inside(pt,rib) and inside(pt,seat),(row['ids'],key,pt,inside(pt,rib),inside(pt,seat))
            attached+=1
        pt=np.array(row['backing'])
        assert inside(pt,rib) and within_any(pt,wind['backing']),row
        attached+=1
    path=np.array(wind['world_path'])
    y=np.array(wind['crest_y'])-.213-.133
    obstruction=triangles(ribs)
    opportunities,open_bays=0,0
    for k,(a,b) in enumerate(zip(path,path[1:])):
        v=unit(b-a);outward=np.array([-v[1],v[0]])
        for t in np.linspace(.08,.92,11):
            pt=xyz(a+(b-a)*t+.040*outward,y[k]+t*(y[k+1]-y[k]))
            hit=N.ray_hits(pt,-xyz(outward,0),shield)
            assert len(hit)>0,(k,t,pt)
            if not np.any(N.ray_hits(pt,-xyz(outward,0),obstruction)<hit.min()):
                open_bays+=1
            opportunities+=1
    assert open_bays>.85*opportunities,(opportunities,open_bays)
    return {'shared_faces':len(seams),'largest_world_corner_gap_m':max(seams),
            'shelf_vertical_sections':probes,'shelf_layers_each':1,'shelf_thickness_m':.056,
            'rib_attachments_verified':attached,'vent_open_samples':open_bays,
            'vent_sample_count':opportunities,'single_paint_hex':PAINT}

def aft_checks():
    model=old_build['superstructures']
    platform=triangles(model['aft_deckhouse'])
    shield=model['aft_upper_shell']
    for i in data['aft_gussets']:
        v,_=last[i]
        foot=v[abs(v[:,1]-5.949)<1e-5].mean(0)+[0,.001,0]
        assert within_any(foot,model['aft_deckhouse']),('foot',i)
        top=v[abs(v[:,1]-6.79)<1e-5]
        a=top.copy();a[:,1]-=.005
        assert sum(within_any(p,shield) for p in a)>=2,('screen',i,top)
    for row in data['portholes']:
        q,n=np.array(row['center']),np.array(row['normal'])
        rim,pane=row['ids']
        assert within_any(q-.004*n,model['aft_deckhouse']) and inside(q-.004*n,triangles([rim]))
        assert inside(q+.026*n,triangles([rim])) and inside(q+.026*n,triangles([pane]))
        outside=triangles([rim,pane])
        r=row['r']
        for a in np.linspace(0.,2*np.pi,16,endpoint=False):
            pt=q+np.array([0,.88*r*np.cos(a),.88*r*np.sin(a)])+.1*n
            hits=distinct(N.ray_hits(pt,-n,platform))
            assert len(hits)>0 and hits.min()>.088,(row,a,hits)
            assert N.ray_hits(pt,-n,outside).min()<hits.min()
    for coaming,lid in zip(data['hatches'][::2],data['hatches'][1::2]):
        vertices=last[coaming][0]
        v=vertices.mean(0)
        assert within_any([v[0],5.948,v[2]],model['aft_deckhouse']) and inside([v[0],5.948,v[2]],triangles([coaming]))
        q=[v[0],5.953+.269,v[2]]
        assert inside(q,triangles([coaming])) and inside(q,triangles([lid]))
    return {'aft_screen_gussets':len(data['aft_gussets']),'portholes':len(data['portholes']),
            'deck_hatches':len(data['hatches'])//2}

def console_checks():
    foot,*top=data['console']
    base=[i for i in input_groups[GROUP] if i in range(11124,11134)]
    q=[0.,10.493,23.82]
    assert within_any(q,base) and inside(q,triangles([foot]))
    q=[0.,10.967,23.82]
    assert inside(q,triangles([foot])) and within_any(q,top)
    return {'deck_and_table_connect':True,'parts':len(data['console'])}

def verify():
    assert A.digest(BASE)==A.digest(LIVE)==data['input_hash']==START
    assert A.digest(OUT)==data['output_hash'] and A.digest(A.OBJ)==A.SOURCE_HASH
    fresh=parts.keys()-input_parts.keys()
    assert fresh=={int(k) for k in data['added']}
    assert len(parts)==data['parts']<=LIMIT and len(parts)==len(ET.parse(OUT).find('ship').findall('part'))
    assert input_parts.keys()<=parts.keys() and set(groups)==set(input_groups)
    assert all(ET.tostring(el)==ET.tostring(parts[i]) for i,el in input_parts.items())
    for g,m in input_groups.items():
        want=[*m,*sorted(fresh)] if g==GROUP else m
        assert groups[g]==want
    assert all(p.get('id')!='1669' for p in parts.values())
    custom=[i for i,p in parts.items() if p.get('id')=='701']
    for i in custom:
        v,f=last[i]
        assert N.volume(v,f)>1e-9 and v[:4,2].mean()>v[4:,2].mean()
        assert B.normal(v[N.F[:2]]).sum(0)[2]>0,i
    verification={'input_ship':str(LIVE),'input_hash':START,'output_hash':data['output_hash'],
                  'count':len(parts),'max_parts':LIMIT,'original_parts_preserved':len(input_parts),
                  '701_abcdfaces_forward':len(custom),'forward_axis':'+Z','snap_tolerance_m':TOL,
                  'new_type_counts':{str(k):sum(int(parts[i].get('id'))==k for i in fresh) for k in (0,701)},
                  'reference_obj':str(A.OBJ),'reference_obj_hash':A.SOURCE_HASH,
                  'source_transform':'XYZ * 15 about OBJ origin','game_load_tested':False,
                  'wind_deflectors':wind_checks(),'aft_deckhouse':aft_checks(),'bridge_console':console_checks()}
    (D/'Verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2),encoding='utf8')
    print('Passed',verification)

if __name__=='__main__':
    verify()



