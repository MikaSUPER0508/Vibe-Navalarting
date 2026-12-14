from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import zipfile

from survey_v34 import D, ROOT, INPUT, V3
from build_v34 import CATALOG, MODEL
from build import SKILL
from survey import BASE


def digest(data):
    return sha256(data).hexdigest()


def write_new(path, raw):
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(raw)
    temp=Path(stream.name)
    try:
        temp.rename(path)
    finally:
        temp.unlink(missing_ok=True)
    assert digest(path.read_bytes())==digest(raw)


def deliver():
    output=ROOT/'OUTPUT'
    saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    live=saves/'Alaska_Hull_V3.3.na'
    target=saves/MODEL.name
    preview=output/f'{MODEL.stem}_Preview.png'
    bundle=output/f'{MODEL.stem}_Delivery.zip'
    assert not any(path.exists() for path in (target,output/MODEL.name,preview,bundle))
    build,verification,structure=[json.loads((D/f'{name}.json').read_text('utf-8'))
                                  for name in ('Build','Verification','Structure')]
    raw=MODEL.read_bytes(); checksum=digest(raw)
    assert structure['passed'] and checksum==build['model_sha256']==verification['sha256']==structure['sha256']
    assert digest(live.read_bytes())==digest(INPUT.read_bytes())==build['input_sha256']

    files={f'{D.name}/{name}':(D/name).read_bytes() for name in (
        MODEL.name,'input.na','Preview.png','Build.json','Verification.json','Structure.json',
        'survey_v34.py','stock_v34.py','build_v34.py','upper_v34.py','check_v34.py',
    )}
    files['README.md']=(D/'README.md').read_bytes()
    files[CATALOG.name]=CATALOG.read_bytes()
    files['alaska_v3/survey.py']=(V3/'survey.py').read_bytes().split(b'\ndef survey():',1)[0]
    for name in ('sculpt.py','prefab.py'):
        files[f'alaska_v3/{name}']=(V3/name).read_bytes()
    for name in ('build.py','layout.py','source.py','study.py'):
        files[f'alaska_hull/{name}']=(BASE/name).read_bytes()
    files['alaska_hull/native_geometry.py']=(SKILL/'native_geometry.py').read_bytes()
    files['gw96_hull/preview.py']=(D.parent/'gw96_hull/preview.py').read_bytes()
    files['alaska_faces/prefabs.py']=(D.parent/'alaska_faces/prefabs.py').read_bytes()

    receipt=dict(source=str(live),source_sha256=build['input_sha256'],installed=str(target),
                 sha256=checksum,parts=build['parts'],game_load=verification['game_load'])
    files['Installation.json']=json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    manifest={name:digest(content) for name,content in files.items()}
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,content in files.items():
            z.writestr(name,content)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(digest(z.read(name))==value for name,value in manifest.items())

    write_new(output/MODEL.name,raw)
    write_new(preview,files[f'{D.name}/Preview.png'])
    assert digest(live.read_bytes())==build['input_sha256']
    write_new(target,raw)
    (D/'Installation.json').write_bytes(files['Installation.json'])
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    deliver()
