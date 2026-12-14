from hashlib import sha256
import json
import zipfile

from model import D, INPUT, MODEL, LIVE, ROOT, SAVES
from deliver_v34 import write_new


def digest(raw):
    return sha256(raw).hexdigest()


def deliver():
    output=ROOT/'OUTPUT';target=SAVES/MODEL.name;copy=output/MODEL.name
    preview=output/f'{MODEL.stem} - Preview.png';bundle=output/f'{MODEL.stem} - Delivery.zip'
    assert not any(p.exists() for p in (target,copy,preview,bundle))
    b,v,s=[json.loads((D/f'{name}.json').read_text('utf-8')) for name in ('Build','Verification','Structure')]
    raw=MODEL.read_bytes();h=digest(raw)
    assert s['passed'] and h==b['model_sha256']==v['sha256']==s['sha256']
    assert digest(LIVE.read_bytes())==digest(INPUT.read_bytes())==b['input_sha256']
    names=(MODEL.name,'input.na','STATE.md','Build.json','Verification.json','Structure.json','MassPrefabs.json','Preview.png',
           'model.py','build.py','check.py','bow.py','rails.py','trim.py','power.py','deliver.py',
           'Propulsion.il','Propeller.il','Drag.il','Hud.il')
    files={f'{D.name}/{name}':(D/name).read_bytes() for name in names}
    files['README.md']=(D/'STATE.md').read_bytes()
    with zipfile.ZipFile(output/'Alaska_Hull_V3.8_Delivery.zip') as z:
        for name in z.namelist():
            if name.endswith(('.py','.csv')):
                files[name]=z.read(name)
    files['alaska_v34/deliver_v34.py']=(D.parent/'alaska_v34'/'deliver_v34.py').read_bytes()
    receipt=dict(source=str(LIVE),source_sha256=b['input_sha256'],installed=str(target),sha256=h,parts=b['parts'],
                 game_load=v['game_load'],speed_35_hp=v['propulsion']['engine_hp_required'])
    files['Installation.json']=json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    manifest={name:digest(content) for name,content in files.items()}
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,content in files.items():
            z.writestr(name,content)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and all(digest(z.read(f))==x for f,x in manifest.items())
    write_new(copy,raw);write_new(preview,files[f'{D.name}/Preview.png'])
    assert digest(LIVE.read_bytes())==b['input_sha256']
    write_new(target,raw)
    (D/'Installation.json').write_bytes(files['Installation.json'])
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    deliver()
