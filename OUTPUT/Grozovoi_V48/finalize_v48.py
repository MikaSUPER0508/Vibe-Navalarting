from extras_v48 import *


def contact(parts,assets,a,b):
    return int(len(intersections(mesh(parts[a],assets),mesh(parts[b],assets))))


def verify(b,physics,cylinders,staff,guards,lanterns,nav):
    _,oldship,old=read(BASE)
    _,ship,parts=read(MODEL)
    assert len(parts)==len(ship.findall('part')) and len(parts)<=LIMIT
    assert old.keys()<=parts.keys() and parts.keys()-old.keys()==b.e.added.keys() and not b.e.removed
    assert group_ids(ship)==b.e.groups
    for name,ids in group_ids(oldship).items():
        assert [i for i in group_ids(ship)[name] if i in old]==ids
    for i,p in old.items():
        current=parts[i]
        adjusted=deepcopy(p)
        if i in physics:
            adjusted.set('ignorePhysics','true')
        if i in (219,223):
            adjusted.find('color').set('hex','657580')
        assert same_xml(adjusted,current),i
    assert all(parts[i].get('ignorePhysics')=='true' for i in b.e.added)
    assets=b.assets
    n=Counter(parts[i].get('id') for i in b.e.added)
    category={row['prefab'] for row in b.catalog if row.get('cl')==3 and row.get('prefab')}
    assert set(n)<=category|{'0'}
    for i in b.e.added:
        if parts[i].get('id')=='0':
            assert N.volume(*N.mesh(parts[i]))>0
    for added in cylinders:
        i=added['new']; j=added['rack']; src=added['template']
        assert parts[i].get('id')==parts[src].get('id')=='1262'
        assert parts[i].find('scale').attrib==parts[src].find('scale').attrib
        hits=contact(parts,assets,i,j)
        assert hits>0
        added['cradle_contact_samples']=hits
    ids=staff['parts']
    connections=((0,1),(1,2),(3,4),(5,6),(4,2),(6,2),(7,8),(9,10),(11,12),(7,2),(9,2),(11,2))
    staff['contacts']={f'{a}/{c}':contact(parts,assets,ids[a],ids[c]) for a,c in connections}
    assert min(staff['contacts'].values())>0
    source_floor=access_deck(old,group_ids(oldship))
    v,f=N.mesh(parts[ids[0]])
    ft=v[v[:,1] < v[:,1].min()+.0001]
    bottom=height(source_floor,ft[:,[0,2]])
    assert np.isfinite(bottom).all() and np.min(bottom-ft[:,1])>-.02
    for row in lanterns+[{'parts':ids,'mount':ref} for ids,ref in zip(nav,(251,248),strict=True)]:
        assert len(row['parts'])==2
        a,c=row['parts']
        assert contact(parts,assets,a,c)>0 and contact(parts,assets,a,row['mount'])>0, row
    for r in guards:
        assert len(r['parts'])=={'艉舷栏杆':6,'挡板后的艉舷栏杆':1,'横艉栏杆':4}[r['section']]
        hits=[contact(parts,assets,i,j) for i,j in zip(r['parts'],r['parts'][1:])]
        if hits:
            assert min(hits)>0
        r['joins']=hits
    physics0=sum(q.get('ignorePhysics')!='true' for q in old.values())
    physics1=sum(q.get('ignorePhysics')!='true' for q in parts.values())
    assert physics0-physics1==len(physics)
    assert all(parts[i].get('id') in PHYSICS_CODES for i in physics)
    report={'sha256':digest(MODEL),'input_sha256':digest(BASE),'obj_sha256':digest(OBJ),'obj_scale':15,
            'parts':len(parts),'previous_count':len(old),'part_limit':LIMIT,
            'stock_codes_counts':dict(sorted(n.items(),key=lambda a:int(a[0]))),
            'physics_active_before':physics0,'physics_active_after':physics1,
            'physics_disabled_ids':physics,'physics_disabled_by_code':dict(Counter(parts[i].get('id') for i in physics)),
            '701_forward_count':previous.v46.check_forward(parts),
            'sites':b.results,'cylinders':cylinders,'stern_staff':staff,'stern_guards':guards,
            'mast_lanterns':lanterns,'possible_additions_skipped':b.rejected,
            'game_load_checked':False}
    write_json(D/'Verification.json',report)
    print('V48',len(parts),len(b.e.added),'physics',physics0,physics1,'details',Counter(r['name'] for r in b.results),flush=True)


def build():
    assert digest(LIVE)==digest(BASE)==SHA
    b=Build()
    assert len(b.e.parts)==4602
    physics=b.remove_cosmetic_physics()
    cylinders=b.marked_cylinders()
    staff=b.stern_staff()
    b.deck_loops()
    b.walls_and_boxes()
    b.deck_accessories()
    guards=aft_guards(b)
    repeat_life_ring(b)
    lanterns=mast_lanterns(b)
    nav=navigation_lights(b)
    b.e.export()
    verify(b,physics,cylinders,staff,guards,lanterns,nav)

if __name__=='__main__':
    build()

