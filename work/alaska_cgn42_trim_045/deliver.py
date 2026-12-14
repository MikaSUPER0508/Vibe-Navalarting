from zipfile import ZIP_DEFLATED, ZipFile
from tempfile import NamedTemporaryFile

from tune import D, WORK, LIVE, SOURCE, OUTPUT, REMOVED, WATER, digest, load, report, read_spec, np, native, json, ET
from tune import remove_auxiliary, apply_tune, set_waterline_datum
from bow_fair import fair_bow, check_contacts, corner_check
from stern_name import add_name, verify_name, make_preview
from speed_check import fit_engine, calm_hud_speed
from audit_na import compare_na


def verify_groups(original, final, removed, bow, name):
    prior = list(original.iter('group'))
    current = list(final.iter('group'))
    assert len(current)==len(prior)+1
    for a,b in zip(prior,current):
        assert {k:v for k,v in a.attrib.items() if k!='ids'}=={k:v for k,v in b.attrib.items() if k!='ids'}
        expected = [int(i) for i in a.get('ids').split(',') if int(i) not in removed]
        if a.get('name')=='Bow bulwark':
            expected.extend(bow['added'])
        assert expected==[int(i) for i in b.get('ids').split(',')]
    assert current[-1].get('name')==name['group']
    assert [int(i) for i in current[-1].get('ids').split(',')]==name['ids']


def verify_geometry(parts, input_parts, geometry_edits, bow):
    minimum_forward = float('inf')
    max_drift = 0.
    count = 0
    for i,p in parts.items():
        if p.get('id')!='701':
            continue
        v,f = native.mesh(p)
        margin = float(v[:4,2].mean()-v[4:,2].mean())
        triangles = v[f[:2]]
        normal = np.cross(triangles[:,1]-triangles[:,0],triangles[:,2]-triangles[:,0]).sum(0)
        assert margin>0 and normal[2]>0, (i,margin,normal)
        minimum_forward = min(minimum_forward,margin)
        count += 1
        if i in geometry_edits:
            before = native.mesh(input_parts[i])[0]
            drift = float(np.linalg.norm(before-v,axis=1).max())
            assert drift < .00001, (i,drift)
            max_drift = max(max_drift,drift)
    for i in bow['added']+bow['changed']:
        corner_check(parts[i])
    for side,data in bow['sides'].items():
        data.update(check_contacts(parts,int(side),data))
    return dict(checked_701=count,min_abcd_forward_margin_m=minimum_forward,
                max_trim_vertex_drift_m=max_drift)


def write_new(path, raw):
    with NamedTemporaryFile(dir=path.parent,delete=False) as stream:
        stream.write(raw)
    temp = type(path)(stream.name)
    try:
        temp.rename(path)
    finally:
        temp.unlink(missing_ok=True)
    assert path.read_bytes()==raw


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def build():
    assert digest(LIVE)==digest(SOURCE)
    document,ship,parts = load(SOURCE)
    _,original,input_parts = load(SOURCE)
    table = read_spec()
    spec = table['parts']
    before = report(parts,spec)
    remove_auxiliary(ship,parts)
    bow = fair_bow(ship,parts)
    name = add_name(ship,parts)
    engine = fit_engine(ship,parts,spec)
    trim = apply_tune(ship,parts,spec)
    trim['datum_ids'] = set_waterline_datum(parts)
    ship.set('description','USS CGN-42 Alaska | Y=0.45 | 20600 t | ALASKA stern name')
    ET.indent(document)
    document.write(OUTPUT,encoding='utf-8',xml_declaration=True)
    _,final,parts = load(OUTPUT)
    removed = REMOVED|set(bow['removed'])|{engine['removed_instance']}
    geometry_edits = set(trim['frame_ids']+trim['datum_ids'])
    assert not geometry_edits.intersection(bow['changed'])
    added = set(bow['added']+name['ids'])
    allowed = set(trim['shell_ids']+trim['house_ids']+bow['changed'])|{engine['replaced_instance']}|geometry_edits
    audit = compare_na(SOURCE,OUTPUT,allow_changed=allowed,allow_removed=removed,max_added=len(added),new_decimals=10)
    assert audit['passed'],audit['errors']
    assert set(audit['removed_ids'])==removed and set(audit['added_ids'])==added
    verify_groups(original,final,removed,bow,name)
    geometry = verify_geometry(parts,input_parts,geometry_edits,bow)
    name = verify_name(parts,name)
    make_preview(parts,name,D/'stern_name_preview.png')
    after = report(parts,spec)
    speed = calm_hud_speed(parts,after)
    assert 20000<after['mass_t']<21000 and abs(after['static_waterline_y_m']-WATER)<.001,after
    assert after['center_distance_m']<.002,after
    assert speed['meets_33_to_35'] and all(x['clearance_below_water_m']>0 for x in speed['propellers']),speed
    for group,increment in [('shell',trim['shell_addition_mm']),('house',trim['house_addition_mm'])]:
        for i in set(trim[f'{group}_ids'])&input_parts.keys():
            assert int(parts[i].find('armor').get('value'))-int(input_parts[i].find('armor').get('value'))==increment
    verification = dict(input_sha256=digest(SOURCE),sha256=digest(OUTPUT),parts=len(parts),geometry=geometry,
                        assembly_build=26890371,assembly_sha256=table['assembly_sha256'],before=before,after=after,
                        trim=trim,removed_auxiliary_ids=sorted(REMOVED),stern=name,bow=bow,engine=engine,speed=speed,
                        runtime_game_loaded=False)
    save_json(D/'MassPrefabs.json',table)
    save_json(D/'Verification.json',verification)
    save_json(D/'Structure.json',audit)
    print(json.dumps(dict(parts=len(parts),after=after,geometry=geometry,speed=speed),ensure_ascii=False,indent=2))
    return verification


def publish():
    v = json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(SOURCE)==digest(LIVE)==v['input_sha256']
    assert digest(OUTPUT)==v['sha256']
    destination = LIVE.parent/OUTPUT.name
    transfer = WORK.parent/'OUTPUT'
    archive = transfer/f'{OUTPUT.stem} - Delivery.zip'
    assert not destination.exists() and not archive.exists()
    assets = (OUTPUT.name,'input.na','Verification.json','Structure.json','IndependentInspect.json','STATE.md',
              'tune.py','deliver.py','bow_fair.py','bow_preview.py','Bow_Comparison.png',
              'stern_name.py','stern_name_preview.png','stern_stock_glyphs.npz','extract_stern_glyphs.py',
              'speed_check.py','MassPrefabs.json','SpeedPrefabs.json','SpeedReplacement.json',
              'Input.json','Bow.json','BowStructure.json','stern_name_report.json',
              '_revise_tune.py','feasibility.py','probe_datum.py','probe_integrated.py',
              'NavalArt_Agent_Kit.zip','零件数据集.zip')
    receipt = dict(source=str(LIVE),source_sha256=v['input_sha256'],destination=str(destination),
                   sha256=v['sha256'],parts=v['parts'],game_runtime_test=False)
    with ZipFile(archive,'x',ZIP_DEFLATED,compresslevel=6) as output:
        hashes = {}
        for name in assets:
            output.write(D/name,name)
            hashes[name] = digest(D/name)
        output.writestr('Installation.json',json.dumps(receipt,ensure_ascii=False,indent=2))
        output.writestr('SHA256.json',json.dumps(hashes,indent=2))
    from hashlib import sha256
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert all(sha256(package.read(n)).hexdigest()==h for n,h in hashes.items())
    for asset_name in ('NavalArt_Agent_Kit.zip', '零件数据集.zip'):
        standalone = transfer / asset_name
        assert not standalone.exists()
        write_new(standalone, (D / asset_name).read_bytes())
        assert digest(standalone) == digest(D / asset_name)
    assert digest(LIVE)==v['input_sha256']
    write_new(destination,OUTPUT.read_bytes())
    assert digest(destination)==v['sha256']
    save_json(D/'Installation.json',receipt)
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    import sys
    if sys.argv[1:]==['publish']:
        publish()
    else:
        build()
