from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from extend_box import D, INPUT, LIVE, MODEL, PREVIOUS, digest, json, model
from deliver_v34 import write_new


def install():
    report = json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(LIVE)==digest(INPUT)==report['input_sha256']
    assert digest(MODEL)==report['sha256']
    output = model.ROOT/'OUTPUT'
    target = model.SAVES/MODEL.name
    copy = output/MODEL.name
    preview = output/f'{MODEL.stem} - Preview.png'
    archive = output/f'{MODEL.stem} - Delivery.zip'
    assert not any(p.exists() for p in (target,copy,preview,archive))
    receipt = dict(source=str(LIVE),source_sha256=report['input_sha256'],installed=str(target),
                   sha256=report['sha256'],parts=report['parts'],game_load=report['game_load'])
    encoded = json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    names = (MODEL.name,'input.na','STATE.md','Build.json','Verification.json','Preview.png',
             'MassPrefabs.json','survey_lower.py','extend_box.py','trim_lower.py',
             'verify_lower.py','install_lower.py')
    payload = {name:(D/name).read_bytes() for name in names}
    payload['Installation.json'] = encoded
    for name in ('Build.json','armor_box.py','verify_box.py'):
        payload['previous/'+name] = (PREVIOUS/name).read_bytes()
    hashes = {name:sha256(data).hexdigest() for name,data in payload.items()}
    with ZipFile(archive,'x',ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in payload.items():
            z.writestr(name,data)
        z.writestr('SHA256.json',json.dumps(hashes,ensure_ascii=False,indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(sha256(z.read(name)).hexdigest()==x for name,x in hashes.items())
    write_new(copy,payload[MODEL.name])
    write_new(preview,payload['Preview.png'])
    assert digest(LIVE)==report['input_sha256']
    write_new(target,payload[MODEL.name])
    assert digest(target)==digest(copy)==report['sha256']
    assert digest(LIVE)==report['input_sha256']
    (D/'Installation.json').write_bytes(encoded)
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    install()
