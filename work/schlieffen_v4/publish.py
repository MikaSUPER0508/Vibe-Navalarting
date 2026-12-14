from pathlib import Path
import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
import zipfile

from delivery import DEST
from survey import BASE, GAME, WORK, sha, ng
from validate import FINAL, axis_normals


def copy_new(source, target):
    if not target.exists():
        with source.open('rb') as src, target.open('xb') as dest:
            shutil.copyfileobj(src,dest)
    assert sha(source)==sha(target),target


def stage_audit(path):
    root=ET.parse(path).getroot()
    parts=root.findall('./ship/part')
    ids={p.get('instanceId') for p in parts}
    assert len(parts)==len(ids)<=2500
    for g in root.findall('./ship/partGroups/group'):
        members=set(g.get('ids').split(','))
        assert members<=ids and g.get('primary') in members
    for p in parts:
        if p.get('id')=='701':
            v,f=ng.mesh(p)
            assert v[:4,2].mean()>v[4:,2].mean() and axis_normals(v)[0].sum(0)[2]>0
    return dict(parts=len(parts),sha256=sha(path))


def run():
    result=json.loads((WORK/'Verification.json').read_text(encoding='utf-8'))
    assert sha(BASE)==result['input_sha256']==sha(WORK/'Input_V3.na')
    assert sha(FINAL)==result['final_sha256']
    stages={}
    for name in ['Schlieffen_V4_Bow.na','Schlieffen_V4_Stern.na','Schlieffen_V4_Hull.na',FINAL.name]:
        stages[name]=stage_audit(WORK/name)
        copy_new(WORK/name,DEST/name)
    for name in ['Verification.json','Build.json','Bow_Comparison.png','Stern_Comparison.png']:
        copy_new(WORK/name,DEST/name)
    copy_new(FINAL,GAME/FINAL.name)
    assert sha(BASE)==result['input_sha256'] and sha(GAME/FINAL.name)==result['final_sha256']
    info=dict(base=str(BASE),base_sha256=sha(BASE),installed=str(GAME/FINAL.name),
              installed_sha256=sha(GAME/FINAL.name),stages=stages,game_loader_check=False)
    (DEST/'Installation.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf8')
    archive=DEST/'Schlieffen_V4_Delivery.zip'
    files={p.relative_to(DEST).as_posix():p for p in DEST.rglob('*') if p.is_file() and p.suffix!='.zip'}
    files['Input_V3.na']=WORK/'Input_V3.na'
    files.update({f'scripts/{p.name}':p for p in WORK.glob('*.py')})
    with zipfile.ZipFile(archive,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as out:
        for name,p in files.items():
            out.write(p,name)
    with zipfile.ZipFile(archive) as check:
        assert check.testzip() is None and set(check.namelist())==set(files)
        assert all(hashlib.sha256(check.read(name)).hexdigest()==sha(p) for name,p in files.items())
    print(json.dumps(dict(installation=info, archive=str(archive), members=len(files), archive_sha256=sha(archive)),ensure_ascii=False))


if __name__=='__main__':
    run()
