from build_v26 import *
from upper import ring
from validate_v8 import exterior

data=json.loads((D/'Build.json').read_text('utf8'))
_,parts,new_groups=R.read(OUT)
meshes={i:R.geom(p) for i,p in parts.items()}

def section(i,y):
    v,f=meshes[i]
    samples=A.section_lines(v[f],1,y).reshape(-1,3)
    if not len(samples):
        return None
    return ring(samples[:,[0,2]],tol=.000004,max_nodes=16)

def safe_intersections(first,second,ys,tol=.000012):
    checks=0
    worst=0.
    for y in ys:
        fs=[section(i,y) for i in first]
        ws=[section(i,y) for i in second]
        for f in fs:
            for w in ws:
                if f is None or w is None:
                    continue
                area=R.area(R.intersect(f,w))
                worst=max(worst,area)
                checks+=1
    assert worst<tol,(first,second,worst)
    return {'comparisons':checks,'max_projected_overlap_m2':worst}

def contact(a,b):
    v=meshes[a][0]
    w=meshes[b][0]
    d=np.linalg.norm(v[:,None]-w[None],axis=2).min(1)
    match=d[d<.001]
    assert len(match)>=4,(a,b,d)
    return float(max(match))

def verify():
    assert A.digest(BASE)==SHA==A.digest(LIVE)
    assert A.digest(OUT)==data['output_sha256'] and A.digest(REF)==data['example_sha256']
    assert len(parts)==data['parts']<=2200
    assert len(parts)==len(ET.parse(OUT).find('ship').findall('part')) and len(new_groups)==10
    assert {int(x) for x in data['added']}==parts.keys()-marked.keys()
    assert {int(x) for x in data['removed']}==marked.keys()-parts.keys()
    assert all(p.get('id')!='1669' and p.find('color').get('hex').upper() not in markers for p in parts.values())
    for k in groups:
        if k!=GROUP:
            assert list(new_groups[k])==list(groups[k])
            assert all(ET.tostring(marked[i])==ET.tostring(parts[i]) for i in groups[k]),k
        assert set(new_groups[k])<=parts.keys()
    custom=[i for i in parts if parts[i].get('id')=='701']
    for i in custom:
        v,f=meshes[i]
        assert v[:4,2].mean()>v[4:,2].mean() and B.normal(v[N.F[:2]]).sum(0)[2]>0 and N.volume(v,f)>1e-9,i

    wraps={}
    for k,base in [('low',7.83),('high',10.4955),('middle',6.003),('aft',5.9035)]:
        check=data[k]
        for i in check['floor']:
            v=meshes[i][0]
            assert abs(v[:,1].min()-base)<.000002 and abs(v[:,1].max()-(base+.05))<.000002,i
        for i in check['wall']:
            v=meshes[i][0]
            assert v[:,1].min()<=base+.00001 and v[:,1].max()>base+.05,i
        wraps[k]=safe_intersections(check['floor'],check['wall'],[base+.003,base+.025,base+.047])
    bow_curve=data['low']['wall'][:-4]
    aft_curve=data['aft']['wall']
    bends=[contact(a,b) for row in (bow_curve,aft_curve) for a,b in zip(row,row[1:])]
    excluded={
        'forward_deck_under_bridge':safe_intersections(data['red_floor'],(10076,10077),[5.939,5.960,5.981]),
        'central_block':safe_intersections(data['middle']['floor'],[10167],[6.007,6.028,6.048]),
        'aft_cabin':safe_intersections(data['aft']['floor'],[data['aft']['block']],[5.907,5.928,5.948]),
    }
    aft=data['aft']
    actual=V.cat(parts,[*aft['floor'],*aft['structure'],*aft['wall']])
    oldids=[*oldmeta['aft']['floor'],*oldmeta['aft']['structure'],*old_aft['aft_upper_shell']]
    original=V.cat(marked,oldids)
    select=np.c_[np.full(125,5.939),np.linspace(-37.04,-20.55,125)]
    widths=[exterior(select,t,1.) for t in (V.source('midback1'),original,actual)]
    max_delta=[float(np.max(abs(x-widths[0]))) for x in widths[1:]]
    assert max_delta[1]<.051 and max_delta[1]<max_delta[0],max_delta
    report={'input_sha256':SHA,'output_sha256':data['output_sha256'],'parts':len(parts),
            'obj_sha256':A.SOURCE_HASH,'source_transform':'XYZ * 15 about OBJ origin',
            'example_sha256':data['example_sha256'],'701_direction_verified':len(custom),
            'wrapped_platforms':wraps,'continuous_curve_world_vertex_gap_m':max(bends),
            'floor_cutouts':excluded,'aft_side_width_error_m':dict(zip(('V25','V26'),max_delta)),
            'game_load_checked':False}
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    print('verified',report)

if __name__=='__main__':
    verify()
