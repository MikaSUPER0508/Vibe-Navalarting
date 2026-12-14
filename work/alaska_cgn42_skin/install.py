from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from thin import D, INPUT, LIVE, MODEL, PREVIOUS, digest, json, model
from deliver_v34 import write_new


def install():
    v = json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(LIVE)==digest(INPUT)==v['input_sha256']
    assert digest(MODEL)==v['sha256']
    out = model.ROOT/'OUTPUT'
    target = model.SAVES/MODEL.name
    copy = out/MODEL.name
    image = out/f'{MODEL.stem} - Preview.png'
    package = out/f'{MODEL.stem} - Delivery.zip'
    assert not any(path.exists() for path in (target,copy,image,package))
    receipt = dict(source=str(LIVE),source_sha256=v['input_sha256'],installed=str(target),
                   sha256=v['sha256'],parts=v['parts'],game_load=v['game_load'],
                   numeral_reference_sha256=digest(PREVIOUS/'input.na'))
    body = json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    names = [MODEL.name,'input.na','STATE.md','Build.json','Verification.json','Preview.png',
             'thin.py','decals.py','verify.py','install.py','MassPrefabs.json']
    files = {name:(D/name).read_bytes() for name in names}
    files['Installation.json'] = body
    manifest = {name:sha256(data).hexdigest() for name,data in files.items()}
    with ZipFile(package,'x',ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in files.items():
            z.writestr(name,data)
        z.writestr('SHA256.json',json.dumps(manifest,indent=2))
    with ZipFile(package) as z:
        assert z.testzip() is None and all(sha256(z.read(k)).hexdigest()==h for k,h in manifest.items())
    write_new(copy,files[MODEL.name])
    write_new(image,files['Preview.png'])
    assert digest(LIVE)==v['input_sha256']
    write_new(target,files[MODEL.name])
    assert digest(target)==digest(copy)==v['sha256'] and digest(LIVE)==v['input_sha256']
    (D/'Installation.json').write_bytes(body)
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    install()
