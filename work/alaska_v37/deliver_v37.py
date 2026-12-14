from pathlib import Path
import json
import zipfile

from survey_v37 import D, ROOT, INPUT, MODEL
from hydro_v37 import custom_template
from deliver_v34 import digest, write_new
from build_v34 import CATALOG
from build import SKILL
from survey import BASE


def deliver():
    output=ROOT/'OUTPUT'
    saves=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
    live=saves/'Alaska_Hull_V3.6.na';target=saves/MODEL.name
    image=output/f'{MODEL.stem}_Preview.png';bundle=output/f'{MODEL.stem}_Delivery.zip'
    comparison=output/f'{MODEL.stem}_Bridge_Comparison.png'
    for p in (target,output/MODEL.name,image,bundle,comparison):
        if p.exists():
            raise FileExistsError(p)
    b,v,s=[json.loads((D/f'{which}.json').read_text('utf-8')) for which in ('Build','Verification','Structure')]
    raw=MODEL.read_bytes();sha=digest(raw)
    assert s['passed'] and sha==b['model_sha256']==v['sha256']==s['sha256']
    assert digest(live.read_bytes())==digest(INPUT.read_bytes())==b['input_sha256']

    files={f'{D.name}/{name}':(D/name).read_bytes() for name in ('input.na',MODEL.name,'Build.json','Verification.json',
          'Structure.json','Preview.png','Bridge_Comparison.png','MassPrefabs.json','STATE.md','survey_v37.py','build_v37.py','rails_v37.py',
          'walls_v37.py','equipment_v37.py','hydro_v37.py','stock_v37.py','check_v37.py')}
    files['README.md']=(D/'README.md').read_bytes()
    files[CATALOG.name]=CATALOG.read_bytes()
    if source_custom:=b['evidence']['hydro']['saved_custom_prefab_sha256']:
        _,custom_hash,custom=custom_template()
        assert custom_hash==source_custom
        files[f'{D.name}/{custom.name}']=custom.read_bytes()
    base=D.parent
    for folder,items in {
        'alaska_v36':('survey_v36.py','build_v36.py','edges_v36.py','radar_v36.py','Build.json'),
        'alaska_v35':('survey_v35.py','stock_v35.py','build_v35.py','Build.json'),
        'alaska_v34':('survey_v34.py','stock_v34.py','build_v34.py','check_v34.py'),
        'alaska_v3':('sculpt.py','prefab.py'),
        'alaska_faces':('prefabs.py',),
        'gw96_hull':('preview.py',),
    }.items():
        for name in items:
            files[f'{folder}/{name}']=(base/folder/name).read_bytes()
    files['alaska_v3/survey.py']=(base/'alaska_v3/survey.py').read_bytes().split(b'\ndef survey():',1)[0]
    for name in ('build.py','layout.py','source.py','study.py'):
        files[f'alaska_hull/{name}']=(BASE/name).read_bytes()
    files['alaska_hull/native_geometry.py']=(SKILL/'native_geometry.py').read_bytes()

    receipt=dict(source=str(live),source_sha256=b['input_sha256'],installed=str(target),local_copy=str(output/MODEL.name),
                 sha256=sha,parts=b['parts'],game_load=v['game_load'])
    files['Installation.json']=json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    manifest={name:digest(content) for name,content in files.items()}
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,content in files.items():
            z.writestr(name,content)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and all(digest(z.read(name))==h for name,h in manifest.items())
    write_new(output/MODEL.name,raw)
    write_new(image,files[f'{D.name}/Preview.png'])
    write_new(comparison,files[f'{D.name}/Bridge_Comparison.png'])
    assert digest(live.read_bytes())==b['input_sha256']
    write_new(target,raw)
    (D/'Installation.json').write_bytes(files['Installation.json'])
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    deliver()
