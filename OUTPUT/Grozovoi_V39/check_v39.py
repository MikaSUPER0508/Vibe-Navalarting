from itertools import combinations
import json

from build_v39 import BASE, B, D, ET, LADDER_CODES, MODEL, N, digest, group_ids, height, limit_y, np, read, write_json
from render_v39 import meshes


def intersections(a,b):
    sel=np.all((a.min(1)[:,None]<=b.max(1))&(a.max(1)[:,None]>=b.min(1)),axis=-1)
    i,j=np.nonzero(sel)
    return np.array(B.segment_hits(a[i],b[j])+B.segment_hits(b[j],a[i]))


def verts(parts,ids,stock):
    return {i:B.world_mesh(parts[i],stock) for i in ids}


def mesh_gap(a,b):
    delta=np.linalg.norm(a[:,None]-b,axis=-1)
    return float(max(delta.min(0).max(),delta.min(1).max()))


def qa():
    report=json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(BASE)==report['input_sha256'] and digest(MODEL)==report['sha256']
    oldroot,oldship,old=read(BASE)
    root,ship,p=read(MODEL)
    added={int(i):v for i,v in report['added'].items()}
    changed=set(map(int,report['changed']))
    assert old.keys()<=p.keys() and set(p)-set(old)==set(added)
    assert len(p)==report['part_count'] and changed=={13560,13611,13612}
    assert [ET.tostring(n) for n in root if n.tag!='ship']==[ET.tostring(n) for n in oldroot if n.tag!='ship']
    assert ship.attrib==dict(oldship.attrib,description='Grozovoi V39 | Mast, access and deck fittings')
    for i in old.keys()-changed:
        assert ET.tostring(old[i])==ET.tostring(p[i]),i
    for key,ids in group_ids(oldship).items():
        assert ids==[i for i in group_ids(ship)[key] if i not in added]
    assert all(p[i].get('ignorePhysics')=='true' for i in added)

    stock=meshes()
    geometry=verts(p,added.keys()|changed,stock)
    surfaces={i:v[f] for i,(v,f) in geometry.items()}
    nr=0
    for i,part in p.items():
        if part.get('id')!='701':
            continue
        v,f=N.mesh(part)
        front=v[f[:2]]
        n=np.cross(front[:,1]-front[:,0],front[:,2]-front[:,0])
        assert np.mean(v[:4,2])>np.mean(v[4:,2]) and n[:,2].sum()>0,i
        if i in added or i in changed:
            assert N.volume(v,f)>1e-8,i
        nr+=1

    deck=B.triangles(old,group_ids(oldship)['Deck'])
    roof=np.concatenate([deck,B.triangles(old,group_ids(oldship)['Upper Screens'])])
    b=report['breakwater']
    adjacent=[]
    for a,c in zip(b['panels'],b['panels'][1:]):
        u,v=geometry[a][0],geometry[c][0]
        d=np.linalg.norm(u[:,None]-v,axis=-1)
        near=np.sort(d.min(1))[:4]
        assert near.max()<.001,(a,c,near)
        adjacent.extend(near.tolist())
    brace_checks={}
    for i in b['panels']+b['braces']:
        v=geometry[i][0]
        lower=v[np.abs(v[:,1]-v[:,1].min())<.042]
        d=height(deck,lower[:,[0,2]])-lower[:,1]
        assert np.isfinite(d).all() and d.max()>.010,(i,d)
        if i in b['braces']:
            overlap=sum(len(intersections(surfaces[i],surfaces[k])) for k in b['panels'])
            assert overlap,(i,'brace needs panel contact')
            brace_checks[i]=int(overlap)

    rise=report['aft_rise']['ids']
    seams=[]
    for a,c in zip(rise,rise[1:]):
        u,v=geometry[a][0],geometry[c][0]
        a_end=u[np.abs(u[:,2]-u[:,2].max())<1e-6]
        c_end=v[np.abs(v[:,2]-v[:,2].min())<1e-6]
        err=mesh_gap(a_end,c_end)
        assert err<.001,(a,c,err)
        seams.append(err)
    for i in rise:
        assert p[i].get('id')=='0'
        v=geometry[i][0]
        feet=v[np.abs(v[:,1]-v[:,1].min())<.00001]
        h=height(deck,feet[:,[0,2]])-feet[:,1]
        assert h.min()>.03,(i,h)

    rail_count=0
    for item in report['fore_rails']:
        y=item['deck_y_m']
        t=roof[np.abs(roof[:,:,1]-y).max(1)<.004]
        for i in item['ids']:
            part=p[i]
            local=stock[part.get('id')][0]
            foot=geometry[i][0][np.abs(local[:,1])<1e-5]
            h=height(t,foot[:,[0,2]])-foot[:,1]
            assert np.isfinite(h).all() and h.min()>.011,(i,h)
            rail_count+=len(foot)

    fixed_treads=[]
    watch={13560,15834}
    observable={i:N.mesh(p[i]) for i in watch}
    for route in report['ladders']:
        for i in route['ids']:
            part=p[i]
            assert int(part.get('id')) in LADDER_CODES
            for j,(v,f) in observable.items():
                hit=intersections(surfaces[i],v[f])
                if not len(hit):
                    continue
                local=((hit-B.xyz(part,'position'))@N.rotation(part.find('rotation')))/B.xyz(part,'scale')
                tread=(local[:,2]>.13)&(hit[:,1]>route['bottom'][1]+.13)&(hit[:,1]<route['top'][1]-.10)
                assert not np.any(tread),(i,j,hit[tread].tolist())
                fixed_treads.append((i,j))

    seats={}
    for item in report['ammunition']:
        selected=[i for i in item['ids'] if added[i]['category']=='ammo support']
        t=np.concatenate([surfaces[i] for i in selected]) if selected else roof
        lo=item['vertical_m'][0]
        q=item['center_xz']
        seat=float(height(limit_y(t,lo,.04,.018),q)[0])
        assert abs(seat-lo)<.016,(item['source'],seat,lo)
        seats[item['source']]=seat-lo

    gun_checks={}
    for gun,ids in ((17,b['panels']+b['braces']),(18,rise)):
        assert p[gun].get('id')=='35913'
        v,f=B.world_mesh(p[gun],stock)
        counts={}
        for i in ids:
            t=surfaces[i]
            use=v[f][np.all((v[f].min(1)<=t.max((0,1)))&(v[f].max(1)>=t.min((0,1))),axis=1)]
            contact=len(intersections(t,use)) if len(use) else 0
            if contact:
                counts[i]=contact
        assert not counts,(gun,counts)
        gun_checks[gun]=len(ids)

    rec={'sha256':digest(MODEL),'input_sha256':digest(BASE),'part_count':len(p),
         'existing_parts_modified':sorted(changed),'verified_701_forward':nr,'shared_breakwater_max_m':max(adjacent),
         'brace_panel_contacts':brace_checks,'aft_rise_shared_section_max_m':max(seams),
         'fore_rail_foot_probes':rail_count,'ladder_runs':len(report['ladders']),
         'observed_ladder_mounting_contacts':fixed_treads,'ammo_locker_base_embed_m':seats,
         'turret_static_mesh_clearance_checked':gun_checks,'game_load_checked':False}
    write_json(D/'Verification.json',rec)
    print(rec,flush=True)


if __name__=='__main__':
    qa()
