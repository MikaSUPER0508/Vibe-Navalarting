from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from revise_armor import D, INPUT, LIVE, MODEL, LOWER, UPPER, digest, json, model
from deliver_v34 import write_new


def install():
    report = json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(LIVE)==digest(INPUT)==report['input_sha256']
    assert digest(MODEL)==report['sha256']
    out = model.ROOT/'OUTPUT'
    target = model.SAVES/MODEL.name
    copy = out/MODEL.name
    image = out/f'{MODEL.stem} - Preview.png'
    archive = out/f'{MODEL.stem} - Delivery.zip'
    assert not any(p.exists() for p in (target,copy,image,archive))
    receipt = dict(source=str(LIVE),source_sha256=report['input_sha256'],installed=str(target),
                   sha256=report['sha256'],parts=report['parts'],game_load=report['game_load'])
    body = json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    names = (MODEL.name,'input.na','STATE.md','Build.json','Verification.json','Preview.png',
             'MassPrefabs.json','revise_armor.py','trim_20000.py','check_20000.py','install_20000.py')
    files = {name:(D/name).read_bytes() for name in names}
    files['Installation.json'] = body
    files['previous_lower/Build.json'] = (LOWER/'Build.json').read_bytes()
    files['previous_upper/Build.json'] = (UPPER/'Build.json').read_bytes()
    hashes = {name:sha256(data).hexdigest() for name,data in files.items()}
    with ZipFile(archive,'x',ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in files.items():
            z.writestr(name,data)
        z.writestr('SHA256.json',json.dumps(hashes,indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(sha256(z.read(k)).hexdigest()==h for k,h in hashes.items())
    write_new(copy,files[MODEL.name])
    write_new(image,files['Preview.png'])
    assert digest(LIVE)==report['input_sha256']
    write_new(target,files[MODEL.name])
    assert digest(target)==digest(copy)==report['sha256'] and digest(LIVE)==report['input_sha256']
    (D/'Installation.json').write_bytes(body)
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    install()
