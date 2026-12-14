from build_v47 import *
from check_v41 import point_distances

def track_qa(parts,groups,runs):
    ids={i for r in runs for i in r['ids']}
    floor=access_deck(parts,groups,ids|{1422,1429})
    shell=stern_upper_surface(parts,groups)
    deck=floor[(floor[:,:,1].min(1)>3.15)&(floor[:,:,1].max(1)<3.89)]
    all_gaps=[]
    out=[]
    for r in runs:
        stations=np.array(r['stations'])
        numbers=r['ids']
        meshes=[N.mesh(parts[i])[0] for i in numbers]
        gaps=[]
        shown=[]
        enclosed=[]
        for j,v in enumerate(meshes):
            a,b=stations[j:j+2]
            surface=v[N.F]
            err=points_close(np.r_[a,b],surface)
            assert err<.00005,(r['type'],numbers[j],err)
            if j>0:
                gap=points_close(a,meshes[j-1][N.F])
                assert gap<.001
                gaps.append(gap)
            elif 'join_to' in r:
                match=N.mesh(parts[r['join_to']])[0]
                gap=points_close(a,match[N.F])
                assert gap<.001
                gaps.append(gap)
            if min(a[:,1].min(),b[:,1].min())<3.25:
                assert r['type'] in ('中轨','外轨')
                continue
            target=np.r_[deck,shell] if 'join_to' in r else deck
            for s in (.21,.5,.79):
                foot=np.linspace(a[0]*(1-s)+a[1]*s,b[0]*(1-s)+b[1]*s,37)
                top=np.linspace(a[2]*(1-s)+a[3]*s,b[2]*(1-s)+b[3]*s,37)
                y=height(target,foot[:,[0,2]])
                assert np.isfinite(y).all(),(r['type'],numbers[j],s)
                shown.extend((top[:,1]-y).tolist());enclosed.extend((foot[:,1]-y).tolist())
        if 'join_to' in r:
            assert min(shown)>.028 and max(enclosed)<.002,(r['type'],min(shown),max(enclosed))
        else:
            assert min(shown)>.040 and max(enclosed)<.002,(r['type'],min(shown),max(enclosed))
        all_gaps.extend(gaps)
        out.append({'type':r['type'],'side':r['side'],'parts':numbers,
                    'seam_m':max(gaps,default=0.),'visible_height_m':[min(shown),max(shown)],
                    'maximum_foot_above_deck_m':max(enclosed)})
    for typ in ('中轨','内轨'):
        r=[x for x in runs if x['type']==typ]
        a,b=(np.array(x['stations'][0]) for x in r)
        assert np.max(np.linalg.norm(a-b,axis=1))<.001
    return out


def stair_qa(parts,groups,stairs,assets):
    f=ship_floor(parts,groups)
    result=[]
    for r in stairs:
        side=r['side']
        v,faces=B.world_mesh(parts[r['stairs']],assets)
        a,b=N.mesh(parts[r['landing']])
        c,d=B.world_mesh(parts[r['guard']],assets)
        contact=intersections(v[faces],a[b])
        guard_contact=intersections(v[faces],c[d])
        assert len(contact)>0 and len(guard_contact)>0
        feet=c[c[:,1]<c[:,1].min()+.00005]
        h=height(a[b],feet[:,[0,2]])
        assert np.isfinite(h).all() and min(h-feet[:,1])>=.008
        foot=v[v[:,1]<v[:,1].min()+.00004]
        z=height(f,foot[:,[0,2]])
        assert np.isfinite(z).all() and min(z-foot[:,1])>.006
        seam=height(f,np.array([[side*3.010,-28.78],[side*3.010,-28.14]]))
        assert np.allclose(seam,r['wood_join_y_m'],atol=.001)
        if side>0:
            rv,rf=B.world_mesh(parts[16534],assets)
            assert len(intersections(v[faces],rv[rf]))==0
        r.update({'stair_to_landing_intersections':len(contact),'stair_to_handrail':len(guard_contact),
                  'foot_immersion_m':float(min(z-foot[:,1]))})
        result.append(r)
    return result


def stern_qa(parts,original,source,modified):
    pairs=((11753,11560),(11754,11559),(11761,11550),(11762,11549))
    checks=hull_qa(parts,modified,pairs)
    l,m,r=stern_corners(parts)
    for i,j,a,b in ((11639,11558,l,m),(11644,11557,m,r)):
        p=N.mesh(parts[i])[0]
        shell=np.r_[N.mesh(parts[j])[0][N.F],N.mesh(parts[11557])[0][N.F]]
        edge=np.linspace(a,b,75)
        seam=points_close(edge,shell)
        assert seam<.001, (i,j,seam)
        checks.append({'deck':i,'hull':j,'seam_m':seam})
    ref=footprint(split(source['stern_34'])[0],True)
    opened,before=deck_coverage(original,ref)
    remained,after=deck_coverage(parts,ref)
    inner=sh.box(-5.50,-67.34,5.50,-64.998)
    patch=remained.intersection(inner)
    assert opened.area>6 and remained.area<.02 and patch.area<.00010
    # The lower anchor channels remain open above their floor, as on the reference.
    cut=sh.union_all([sh.box(1.08,-67.02,1.43,-65.3),sh.box(-1.43,-67.02,-1.08,-65.3)])
    assert after.intersection(cut).area==0
    return checks,{'missing_m2_before':opened.area,'diff_m2_after_including_exterior_outline':remained.area,
                   'inner_stern_diff_m2_after':patch.area}


def run():
    assert digest(LIVE)==digest(BASE)==SHA
    e=Edit()
    orig_root,orig_ship,original=read(BASE)
    assert len(original)==4553
    source=obj()
    assets=v46.prefab_meshes()
    repaired=close_stern(e)
    tracks=revise_rails(e,source)
    wired=cables(e)
    stairs=make_stairs(e,assets)
    e.export()
    root,ship,parts=read(MODEL)
    g=group_ids(ship)
    assert len(parts)==len(ship.findall('part'))==PART_LIMIT and g==e.groups
    assert set(parts)-set(original)==set(e.added) and set(original)-set(parts)==set(e.removed)
    assert all(same_xml(parts[i],original[i]) for i in set(original)&set(parts) if i not in e.changed)
    assert all(same_xml(x,y) for x,y in zip((x for x in orig_root if x.tag!='ship'),
                                           (y for y in root if y.tag!='ship'),strict=True))
    for name,members in g.items():
        assert set(members)<=parts.keys()
        assert [i for i in members if i in original]==[i for i in group_ids(orig_ship)[name] if i in parts]
    for i,r in wired.items():
        p=parts[i]
        assert p.get('id')=='251'
        q=p.find('rope')
        a,b=[[float(q.get(k+c)) for c in 'XYZ'] for k in ('start','end')]
        assert np.allclose(a,r['a'],atol=1e-7) and np.allclose(b,r['b'],atol=1e-7)
        assert abs(float(q.get('diameter'))-r['diameter_m'])<1e-7
        assert np.linalg.norm(B.xyz(p,'position')-(np.array(a)+b)/2)<1e-7
    seams,coverage=stern_qa(parts,original,source,repaired)
    qa={'sha256':digest(MODEL),'input_sha256':SHA,'obj_sha256':digest(OBJ),'obj_scale':15,
        'parts':len(parts),'previous_parts':len(original),'added':e.added,'removed':e.removed,
        'changed':e.changed,'stern_seams':seams,'stern_top_footprint':coverage,
        'tracks':track_qa(parts,g,tracks),'stairs':stair_qa(parts,g,stairs,assets),'251_cables':wired,
        '701_forward_count':v46.check_forward(parts),'game_load_checked':False}
    write_json(D/'Verification.json',qa)
    print('V47',len(parts),'seams max m',max(x['seam_m'] for x in seams),coverage,
          'tracks',len(tracks),'stairs',len(stairs),'cables',len(wired),flush=True)

if __name__=='__main__':
    run()

