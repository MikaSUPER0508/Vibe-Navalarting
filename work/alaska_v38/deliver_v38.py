import json
import zipfile

from survey_v38 import D, V37, ROOT, INPUT, MODEL, LIVE, SAVES
from deliver_v34 import digest, write_new


def deliver():
    output=ROOT/'OUTPUT'
    target=SAVES/MODEL.name
    model_copy=output/MODEL.name
    preview=output/f'{MODEL.stem}_Preview.png'
    bundle=output/f'{MODEL.stem}_Delivery.zip'
    for p in (target,model_copy,preview,bundle):
        if p.exists():
            raise FileExistsError(p)
    build,verify,audit=[json.loads((D/f'{name}.json').read_text('utf-8'))
                        for name in ('Build','Verification','Structure')]
    raw=MODEL.read_bytes();s=digest(raw)
    assert audit['passed'] and s==build['model_sha256']==verify['sha256']==audit['sha256']
    assert digest(LIVE.read_bytes())==digest(INPUT.read_bytes())==build['input_sha256']
    files={f'{D.name}/{name}':(D/name).read_bytes() for name in (
        'input.na',MODEL.name,'Build.json','Verification.json','Structure.json','MassPrefabs.json','Preview.png','STATE.md',
        'survey_v38.py','build_v38.py','check_v38.py','deliver_v38.py')}
    prior=ROOT/'OUTPUT/Alaska_Hull_V3.7_Delivery.zip'
    with zipfile.ZipFile(prior) as z:
        for name in z.namelist():
            if name.endswith('.py') or name.endswith('.csv') or name in {
                    'alaska_v35/Build.json','alaska_v36/Build.json','alaska_v37/Build.json'}:
                files[name]=z.read(name)
    files['alaska_v34/Build.json']=(V37.parent/'alaska_v34/Build.json').read_bytes()
    files['README.md']=(D/'STATE.md').read_bytes()
    receipt=dict(installed=str(target),disk_copy=str(model_copy),source=str(LIVE),source_sha256=build['input_sha256'],
                 sha256=s,parts=build['parts'],game_load=verify['game_load'])
    files['Installation.json']=json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    manifest={name:digest(content) for name,content in files.items()}
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name,content in files.items():
            z.writestr(name,content)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with zipfile.ZipFile(bundle) as z:
        assert z.testzip() is None and all(digest(z.read(f))==h for f,h in manifest.items())
    write_new(model_copy,raw)
    write_new(preview,files[f'{D.name}/Preview.png'])
    assert digest(LIVE.read_bytes())==build['input_sha256']
    write_new(target,raw)
    (D/'Installation.json').write_bytes(files['Installation.json'])
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    deliver()
