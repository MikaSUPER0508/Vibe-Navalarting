from collections import Counter
from accessories_v46 import *


def contact(a,b,parts,assets):
    v,f = B.world_mesh(parts[a],assets)
    u,g = B.world_mesh(parts[b],assets)
    return intersections(v[f],u[g])


def verify_gear(parts,boats,anchors,assets,floor):
    racks=[]
    for row in boats[:4]:
        ids=row['ids']
        for rack_id,entry in zip(ids[1::3],row['contacts'],strict=True):
            rv,rf=B.world_mesh(parts[rack_id],assets)
            foot=rv[rv[:,1]<rv[:,1].min()+.002]
            xs=foot[:,0].min(),foot[:,0].max()
            actual=[deck_at(floor,x,entry['z_m'],entry['deck_m'],down=.12) for x in xs]
            hits=contact(ids[0],rack_id,parts,assets)
            cx=(rv[:,0].max()+rv[:,0].min())/2
            assert len(hits)>0 and hits[:,0].min()<cx-.025 and hits[:,0].max()>cx+.025 and all(y is not None for y in actual)
            assert min(actual)-foot[:,1].min()>-.007
            racks.append({'boat':ids[0],'rack':rack_id,'touches_both_shoulders':True,
                          'mesh_contact_samples':len(hits)})
    anchor_connections=[]
    v,f=assets['1194']
    rings=[t for t in split(v[f]) if t[:,:,1].min()>2.74 and t[:,:,1].max()>3.3]
    assert len(rings)==2
    for row in anchors[:2]:
        link, shank=row['last_link_id'],row['anchor_id']
        v,f=B.world_mesh(parts[link],assets)
        tail=np.concatenate([B.world(parts[shank],t.reshape(-1,3)).reshape(t.shape) for t in rings])
        hits=intersections(v[f],tail)
        eye=B.world(parts[shank],np.array([[0.,3.154,0.]]))[0]
        assert np.linalg.norm(eye-row['anchor_eye_world_m'])<1e-7
        assert len(hits)>0
        anchor_connections.append({'anchor':shank,'chain_link':link,
                                   'tail_eye_world_m':eye.tolist(),'mesh_contact_samples':len(hits)})
    end=anchors[-1]['ids']
    assert len(contact(end[-1],end[-2],parts,assets))>0
    assert len(contact(end[-1],end[-3],parts,assets))>0
    anchor_connections.append({'anchor':end[-1],'chain_link':end[-3],
                               'mesh_contact_samples':len(contact(end[-1],end[-3],parts,assets))})
    return racks,anchor_connections


def merge_qa(previous,parts,merges):
    joins={}
    for row in merges:
        j,i=row['removed'],row['kept']
        same=joins.pop(j,{j})
        joins.setdefault(i,{i}).update(same)
    rows=[]
    for keep,old_ids in joins.items():
        v,f=N.mesh(parts[keep]); ts=[]
        for i in old_ids:
            u,g=N.mesh(previous[i])
            ts.extend(u[g])
        error=points_close(surface_samples(v[f]),np.asarray(ts))
        assert error < .001, (keep,sorted(old_ids),error)
        rows.append({'kept':keep,'old':sorted(old_ids),'max_exterior_sample_m':error})
    return rows


def verify(edit,source,assets,stern_parts,joins,rails,merges,boats,chains,details,reorient):
    original_root,original_ship,old=read(BASE)
    root,ship,parts=read(MODEL)
    assert len(parts)==len(ship.findall('part'))==PART_LIMIT
    assert parts.keys()-old.keys()==edit.added.keys() and old.keys()-parts.keys()==edit.removed.keys()
    assert all(same_xml(parts[i],old[i]) for i in parts.keys()&old.keys() if i not in edit.changed)
    assert {k:v for k,v in ship.attrib.items() if k!='description'}=={
        k:v for k,v in original_ship.attrib.items() if k!='description'}
    assert all(same_xml(a,b) for a,b in zip((q for q in root if q.tag!='ship'),
                                          (q for q in original_root if q.tag!='ship'),strict=True))
    assert all(same_xml(a,b) for a,b in zip((q for q in ship if q.tag not in ('part','partGroups')),
                                          (q for q in original_ship if q.tag not in ('part','partGroups')),strict=True))
    groups=group_ids(ship)
    assert groups==edit.groups
    for name,old_group in group_ids(original_ship).items():
        assert [i for i in groups[name] if i in old]==[i for i in old_group if i in parts]
        assert set(groups[name])<=parts.keys()
    assert all(parts[i].get('ignorePhysics')=='true' for i in edit.added)
    for i in edit.added:
        if parts[i].get('id') in ('0','701'):
            v,f=N.mesh(parts[i])
            assert N.volume(v,f)>1e-8, i
    assert '1669' not in {parts[i].get('id') for i in edit.added}
    floor=ship_floor(parts,groups)
    cn=Counter(parts[i].get('id') for i in edit.added)
    racks,connected=verify_gear(parts,boats,chains,assets,floor)
    report={
        'sha256':digest(MODEL),'input_sha256':digest(BASE),'obj_sha256':digest(OBJ),'obj_multiplier':15,
        'original_count':len(old),'parts':len(parts),'part_limit':PART_LIMIT,
        'added':edit.added,'removed':edit.removed,'changed':edit.changed,
        'native_catalog_part_counts':dict(sorted(cn.items(),key=lambda r:int(r[0]))),
        'all_701_front_faces_verified':check_forward(parts),'renumbered_701_without_shape_change':reorient,
        'stern_seams':hull_qa(parts,stern_parts,joins),
        'rails':rail_qa(parts,rails),'hull_merges':merge_qa(old,parts,merges),
        'parts_saved_by_merging':len(merges),'boats_and_cranes':boats,'rack_mesh_contacts':racks,
        'anchor_systems':chains,'anchor_tail_mesh_contacts':connected,'accessory_sites':details,
        'game_load_checked':False,
    }
    write_json(D/'Verification.json',report)
    print('V46',len(parts),'added',len(edit.added),'removed',len(edit.removed),
          'native',sum(n for code,n in cn.items() if code not in ('0','701')),
          'max stern joint',max(x['seam_m'] for x in report['stern_seams']),flush=True)


def build():
    assert digest(BASE)==SOURCE_HASH==digest(LIVE)
    edit=Edit()
    assert len(edit.parts)==4358
    source=obj()
    assets=prefab_meshes()
    reorientation=repair_user_indices(edit)
    stern_parts,joins=stern(edit)
    rails=tracks(edit,source)
    merges=merge_shell(edit)
    floor=ship_floor(edit.parts,edit.groups)
    boats=vessel_support(edit,floor,source,assets)
    chains=anchors(edit,floor,source,assets)
    details,stats=accessory_candidates(edit,floor,source,assets)
    edit.export()
    verify(edit,source,assets,stern_parts,joins,rails,merges,boats,chains,details,reorientation)


if __name__=='__main__':
    build()

