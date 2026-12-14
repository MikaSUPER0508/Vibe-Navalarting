from build_v10 import *
from validate_v9 import seam
from review_v8 import view, scene, raster
from measure_joins import plant, closest, samples

def offset_on_both_sides(z, rows, parts):
    pts=np.concatenate([samples(np.asarray(row),.035) for row in rows])
    distances=[float(closest(pts,plant(parts,2,z,side)).max()*1000) for side in (True,False)]
    return {'samples':len(pts),'left_mm':distances[0],'right_mm':distances[1],'max_mm':max(distances)}

def qa():
    s0,a,g0=read(INPUT)
    s1,b,g1=read(MODEL)
    old=set(a)
    assert len(old)==517 and old <= set(b)
    assert all(canonical(a[i])==canonical(b[i]) for i in old)
    all_members=[i for g in g1.values() for i in g]
    assert len(all_members)==len(b) and set(all_members)==set(b)
    assert all(int(g.get('primary')) in g1[g.get('name')] for g in s1.findall('./partGroups/group'))
    assert Counter(b[i].get('id') for i in g1['Bow Anchors'])==Counter({'894':2,'1194':2})
    folded=[]
    forward=[]
    for i,p in b.items():
        if p.get('id')!='701':continue
        v,f=R.actual(p)
        h=float(v[:4,2].mean()-v[4:,2].mean())
        normal=float(B.normal(v[f[:2]]).sum(0)[2])
        if N.volume(v,f)<=1e-9 or min(normal,h)<=0 or jacobian_min(v[:4],v[4:])<-1e-8:
            folded.append(i)
        forward.append(h)
    assert not folded,folded
    data=json.loads((D/'Build.json').read_text('utf8'))
    assert data['output_sha256']==R.digest(MODEL)
    parts=[b[i] for k in ('Hull Midbody','Stern Hull','Bow Hull','Anchor Recesses') for i in g1[k]]
    decks=[b[i] for i in g1['Deck']]
    joins={}
    for sg,l1,l2,title in [(1,FWD,FWD_SOURCE,'bow'),(-1,AFT,AFT_SOURCE,'stern')]:
        ho,do,hs,ds,port=data['join_rows'][str(sg)]
        for z,row,k,name in [(l1,ho,parts,'midbody_hull'),(l1,do,decks,'midbody_deck'),
                               (l2,hs,parts+decks,'source_hull')]:
            label=f'{title}_{name}'
            joins[label]=seam(label,2,z,row,k,k)
        joins[f'{title}_source_deck']=offset_on_both_sides(l2,[ds,port],parts+decks)
    assert all(j['max_mm']<=1 for j in joins.values()),joins
    metrics=json.loads((D/'Render_metrics.json').read_text('utf8'))
    report={'input_sha256':R.digest(INPUT),'obj_sha256':R.digest(D.parent/'thunder_stage1/雷暴.obj'),
            'save_sha256':R.digest(MODEL),'retained_parts_unchanged':len(old),
            'added_parts':len(b)-len(old),'total_parts':len(b),
            'types':Counter(p.get('id') for p in b.values()),
            'checked_701':len(forward),'minimum_abcd_forward_m':min(forward),
            'tolerance_mm':1,'join_check':joins,'image_depth_sample':metrics,
            'bow_rims_and_chainway_source':True,'runtime_verified':False}
    (OUT/'Grozovoi_V10_Verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    return report

if __name__=='__main__':
    qa()

