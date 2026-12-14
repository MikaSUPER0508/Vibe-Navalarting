from pathlib import Path
import json
import zipfile

from survey_v35 import D, V34, V3, ROOT, INPUT, MODEL
from deliver_v34 import digest, write_new
from build_v34 import CATALOG
from build import SKILL
from survey import BASE


def deliver():
    output=ROOT/'OUTPUT'
    saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    source=saves/'Alaska_Hull_V3.4.na'
    dest=saves/MODEL.name
    preview=output/f'{MODEL.stem}_Preview.png'
    bundle=output/f'{MODEL.stem}_Delivery.zip'
    for p in (dest,output/MODEL.name,preview,bundle):
        if p.exists():
            raise FileExistsError(p)
    build,verification,structure=[json.loads((D/f'{name}.json').read_text('utf-8'))
                                  for name in ('Build','Verification','Structure')]
    model=MODEL.read_bytes();checksum=digest(model)
    assert structure['passed'] and checksum==build['model_sha256']==verification['sha256']==structure['sha256']
    assert digest(source.read_bytes())==digest(INPUT.read_bytes())==build['input_sha256']

    entries={f'{D.name}/{name}':(D/name).read_bytes() for name in (
        'input.na',MODEL.name,'Build.json','Verification.json','Structure.json','Preview.png',
        'survey_v35.py','stock_v35.py','build_v35.py','mast_v35.py','fittings_v35.py','check_v35.py',
    )}
    entries['README.md']=(D/'README.md').read_bytes()
    entries[CATALOG.name]=CATALOG.read_bytes()
    entries['alaska_v3/survey.py']=(V3/'survey.py').read_bytes().split(b'\ndef survey():',1)[0]
    for name in ('sculpt.py','prefab.py'):
        entries[f'alaska_v3/{name}']=(V3/name).read_bytes()
    for name in ('survey_v34.py','build_v34.py','check_v34.py','stock_v34.py'):
        entries[f'alaska_v34/{name}']=(V34/name).read_bytes()
    for name in ('build.py','layout.py','source.py','study.py'):
        entries[f'alaska_hull/{name}']=(BASE/name).read_bytes()
    entries['alaska_hull/native_geometry.py']=(SKILL/'native_geometry.py').read_bytes()
    entries['gw96_hull/preview.py']=(D.parent/'gw96_hull/preview.py').read_bytes()
    entries['alaska_faces/prefabs.py']=(D.parent/'alaska_faces/prefabs.py').read_bytes()

    receipt=dict(source=str(source),source_sha256=build['input_sha256'],installed=str(dest),
                 sha256=checksum,parts=build['parts'],game_load=verification['game_load'])
    entries['Installation.json']=json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    manifest={name:digest(raw) for name,raw in entries.items()}
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,raw in entries.items():
            z.writestr(name,raw)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None
        assert all(digest(z.read(name))==sha for name,sha in manifest.items())

    write_new(output/MODEL.name,model)
    write_new(preview,entries[f'{D.name}/Preview.png'])
    assert digest(source.read_bytes())==build['input_sha256']
    write_new(dest,model)
    (D/'Installation.json').write_bytes(entries['Installation.json'])
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    deliver()
