from hashlib import sha256
from zipfile import ZIP_DEFLATED, ZipFile

from revise import D, INPUT, LIVE, MODEL, digest, json, model
from deliver_v34 import write_new


def install():
    b,v = [json.loads((D/f'{name}.json').read_text('utf-8'))
           for name in ('Build','Verification')]
    checksum = digest(MODEL)
    assert b['model_sha256']==v['sha256']==checksum
    assert digest(LIVE)==digest(INPUT)==b['input_sha256']
    output = model.ROOT/'OUTPUT'
    target = model.SAVES/MODEL.name
    copy = output/MODEL.name
    picture = output/f'{MODEL.stem} - Preview.png'
    archive = output/f'{MODEL.stem} - Delivery.zip'
    assert not any(p.exists() for p in (target,copy,picture,archive))
    receipt = dict(source=str(LIVE),source_sha256=b['input_sha256'],installed=str(target),
                   sha256=checksum,parts=v['parts'],game_load=v['game_load'])
    receipt_raw = json.dumps(receipt,ensure_ascii=False,indent=2).encode('utf-8')
    files = {name:(D/name).read_bytes() for name in (
        MODEL.name,'input.na','STATE.md','Build.json','Verification.json','Preview.png',
        'revise.py','anchor_shape.py','verify.py','deliver.py','stock.npz')}
    files['Installation.json'] = receipt_raw
    manifest = {name:sha256(data).hexdigest() for name,data in files.items()}
    with ZipFile(archive,'x',ZIP_DEFLATED,compresslevel=6) as z:
        for name,data in files.items():
            z.writestr(name,data)
        z.writestr('SHA256.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert {name:sha256(z.read(name)).hexdigest() for name in files}==manifest
    write_new(copy,files[MODEL.name])
    write_new(picture,files['Preview.png'])
    assert digest(LIVE)==b['input_sha256']
    write_new(target,files[MODEL.name])
    assert digest(LIVE)==b['input_sha256'] and digest(target)==digest(copy)==checksum
    (D/'Installation.json').write_bytes(receipt_raw)
    print(json.dumps(receipt,ensure_ascii=False))


if __name__=='__main__':
    install()
