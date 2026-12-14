from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import shutil
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
OLD = D.parent / 'petro_superstructure_v11_20261116'
REF = D.parent / 'petro_funnels_20261116'
SAVES = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
SCRIPTS = Path.home() / '.codex/skills/navalart-native-shipwright/scripts'
sys.path[:0] = [str(REF / '_deps'), str(SCRIPTS)]
import numpy as np
import native_geometry as ng


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def info(path):
    return {'path': str(path), 'sha256': sha(path)}


def canon(e):
    return e.tag, tuple(sorted(e.attrib.items())), (e.text or '').strip(), tuple(canon(x) for x in e)


def load(path):
    root = ET.parse(path).getroot()
    ship = root.find('ship')
    byid = {int(e.get('instanceId')): e for e in ship.findall('part')}
    assert len(byid) == len(ship.findall('part'))
    return root, byid


def vec(e, tag):
    return np.array([float(e.find(tag).get(k)) for k in 'xyz'])


def bounds(e):
    raw = ng.mesh(e)
    if raw is None:
        q = vec(e, 'position')
        return np.array([q,q])
    v, _ = raw
    return np.array([v.min(0),v.max(0)])


def groups(root):
    return [(g, {int(x) for x in g.get('ids','').split(',') if x}) for g in root.findall('./ship/partGroups/group')]


def descriptor(i,e,tags,members):
    v = bounds(e)
    return dict(i=i, type=e.get('id'), tag=tags.get(str(i)), color=e.find('color').get('hex') if e.find('color') is not None else None,
                pos=np.round(vec(e,'position'),5).tolist(), rot=np.round(vec(e,'rotation'),5).tolist(),
                scale=np.round(vec(e,'scale'),5).tolist(), lo=np.round(v[0],5).tolist(), hi=np.round(v[1],5).tolist(),
                groups=members.get(i,[]))


def same_geometry(a,b):
    if a.get('id')!=b.get('id'): return False
    va=ng.mesh(a);vb=ng.mesh(b)
    if va is not None and vb is not None:
        return np.max(abs(va[0]-vb[0]))<.00015
    return (
        np.max(abs(vec(a,'position')-vec(b,'position')))<.00015
        and np.max(abs(vec(a,'scale')-vec(b,'scale')))<.00015
        and np.max(abs((vec(a,'rotation')-vec(b,'rotation')+180)%360-180))<.002
    )


def compare(byid, previous, desc):
    a,b=set(byid),set(previous)
    changed=[i for i in sorted(a&b) if not same_geometry(byid[i],previous[i])]
    paint=[i for i in sorted(a&b) if i not in changed and canon(byid[i].find('color'))!=canon(previous[i].find('color'))]
    return dict(added=[desc[i] for i in sorted(a-b)], removed=sorted(b-a),
                geometry_changed=[desc[i] for i in changed], paint_changed=[desc[i] for i in paint])


def main():
    inp=SAVES/'V11_Upper_Structure_Blank.1.na'
    alt=SAVES/'Project.24 Vasily Mikhailovich Altfater.na'
    old=OLD/'V11_Upper_Structure_Blank.na'
    installed_old=SAVES/'V11_Upper_Structure_Blank.na'
    obj=json.loads((REF/'source_inventory.json').read_text('utf8'))
    reference=Path(obj['path'])
    original=Path(r'E:\海军素材\模型\彼得罗巴甫洛夫斯克\彼得罗巴甫洛夫斯克.obj')
    source=info(reference)
    assert source['sha256']==obj['sha256'], source
    for p,q in [(inp,D/'input.na'),(alt,D/'altfatter_reference.na')]:
        if not q.exists():
            shutil.copy2(p,q)
        assert sha(p)==sha(q)
    source_report=dict(ship=info(inp),altfater=info(alt),historical_obj=source,original_obj=info(original),
                       obj_scale=obj['scale'],obj_transform=obj['transformation'],
                       generated_V11=info(old),earlier_user_save=info(installed_old))
    (D/'sources.json').write_text(json.dumps(source_report,ensure_ascii=False,indent=2),'utf8')
    root,parts=load(D/'input.na')
    _,oldparts=load(old)
    _,earlier=load(installed_old)
    ar,altparts=load(D/'altfatter_reference.na')
    tags=json.loads((OLD/'build_manifest.json').read_text('utf8'))['tag_by_id']
    members=defaultdict(list)
    for g,ids in groups(root):
        for i in ids:
            members[i].append(g.get('hotkey'))
    desc={i:descriptor(i,p,tags,members) for i,p in parts.items()}
    altmembers=defaultdict(list)
    for g,ids in groups(ar):
        for i in ids:
            altmembers[i].append(g.get('hotkey'))
    is_rail=lambda p: 800<=int(p.get('id'))<=815
    rails=[q for i,q in desc.items() if is_rail(parts[i])]
    altrails=[descriptor(i,p,{},altmembers) for i,p in altparts.items() if is_rail(p)]
    src_names=[q for q in obj['objects'] if any(k in q['name'].lower() for k in ['rail','shield','breakwater','bulwark','wave','bridge','superstructure'])]
    result=dict(parts=len(parts),types=dict(Counter(p.get('id') for p in parts.values())),
             groups=[dict(name=g.get('name'),hotkey=g.get('hotkey'),members=len(ids),missing=sorted(ids-set(parts))) for g,ids in groups(root)],
             refs=source_report,
             rail_instances=rails,altfater_rails=altrails,altfater_parts=len(altparts),
             compare_generated=compare(parts,oldparts,desc),compare_previous_user=compare(parts,earlier,desc),
             obj_candidate_objects=src_names)
    (D/'survey.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    (D/'parts.json').write_text(json.dumps(desc,ensure_ascii=False,separators=(',',':')),'utf8')
    print('parts/types/groups',len(parts),result['types'],result['groups'])
    print('reference',source_report)
    for k in ['compare_generated','compare_previous_user']:
        print(k,{x:len(y) for x,y in result[k].items()})
        for cat,values in result[k].items():
            if cat=='removed':
                print('removed by original tag',Counter(tags.get(str(i)) for i in values))
                continue
            print(cat,'tag and type',Counter((v['tag'],v['type']) for v in values).most_common(55))
    print('rails',len(rails),Counter(q['type'] for q in rails),'Altfater rails',len(altrails),Counter(q['type'] for q in altrails))
    for q in rails:
        print('rail',q)
    print('OBJ rail names',len(src_names),Counter(q['name'].rsplit('_',1)[0] for q in src_names).most_common(55))


if __name__=='__main__':
    main()
