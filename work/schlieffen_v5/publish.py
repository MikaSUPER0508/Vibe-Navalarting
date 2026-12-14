import hashlib
import json
import shutil
import zipfile

from study import HERE,INPUT,LIVE
from build import FINAL
from preview import DEST
from survey import GAME,sha
from validate import load,axis_normals
import delivery as assets


def copy_verified(source,destination):
    if not destination.exists():
        with source.open('rb') as inp,destination.open('xb') as out:
            shutil.copyfileobj(inp,out)
    assert sha(source)==sha(destination),destination


def verify_ship(path):
    parts,groups,mesh=load(path)
    assert len(parts)<=2500
    assert all(known in parts for group in groups.values() for known in group)
    for i,e in parts.items():
        assert e.get('id')!='228'
        if e.get('id')=='701':
            v,f=mesh[i]
            assert v[:4,2].mean()>v[4:,2].mean() and axis_normals(v)[0].sum(0)[2]>0
    return dict(parts=len(parts),sha256=sha(path))


def main():
    audit=json.loads((HERE/'Verification.json').read_text(encoding='utf-8'))
    assert sha(INPUT)==sha(LIVE)==audit['current_sha256']
    assert sha(FINAL)==audit['final_sha256']
    assert not (audit['reds_remaining'] or audit['front_failed'] or audit['twisted_new_faces'])
    assert all(x['module_to_neighbor']['max_mm']<=1 for x in audit['rim_links'].values())
    assert all(a['probes'][1]['collisions']==0 for a in audit['hawse_clearance'].values())
    report=json.loads((HERE/'Build.json').read_text(encoding='utf-8'))
    files=[FINAL.name,'Schlieffen_V5_Bow.na','Schlieffen_V5_Stern.na']
    stages={name:verify_ship(HERE/name) for name in files}
    for name in files+['Build.json','Verification.json','Study.json']:
        copy_verified(HERE/name,DEST/name)
    assets.DEST=DEST
    parts,_,meshes=load(FINAL)
    modules=[]
    for suffix,key in [('Port','hawse_-1'),('Starboard','hawse_1'),('Stern','hawse_stern')]:
        ids=report['audit'][key]['ids']
        modules.append(assets.custom('Schlieffen_V5_Hawse_'+suffix,ids,parts,meshes,1 if suffix=='Starboard' else -1))
    (DEST/'Module_Installation.json').write_text(json.dumps(modules,ensure_ascii=False,indent=2),encoding='utf-8')
    # ShipSaves is a separate publication target. Verify the user's live V4 again before copying.
    assert sha(LIVE)==audit['current_sha256']
    target=GAME/FINAL.name
    copy_verified(FINAL,target)
    assert sha(LIVE)==audit['current_sha256']
    details=dict(source=str(LIVE),source_sha256=sha(LIVE),installed=str(target),sha256=sha(target),stages=stages)
    (DEST/'Installation.json').write_text(json.dumps(details,ensure_ascii=False,indent=2),encoding='utf-8')
    bundle=DEST/'Schlieffen_V5_Delivery.zip'
    source={p.relative_to(DEST).as_posix():p for p in DEST.rglob('*') if p.is_file() and p.suffix!='.zip'}
    source[INPUT.name]=INPUT
    source.update({f'scripts/{p.name}':p for p in HERE.glob('*.py')})
    with zipfile.ZipFile(bundle,'x',compression=zipfile.ZIP_DEFLATED) as out:
        for title,path in source.items():
            out.write(path,title)
    with zipfile.ZipFile(bundle) as check:
        assert check.testzip() is None and set(check.namelist())==set(source)
        assert all(hashlib.sha256(check.read(name)).hexdigest()==sha(path) for name,path in source.items())
    print(json.dumps(dict(**details,modules=[(m['name'],m['check']['parts']) for m in modules],
               bundle_members=len(source),zip_sha256=sha(bundle)),ensure_ascii=False))


if __name__=='__main__':
    main()
