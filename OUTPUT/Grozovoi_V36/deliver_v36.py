import os
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from build_v36 import D, MODEL, SNAPSHOT, SOURCE, digest, json, write_json


def deliver():
    verification = D/'Verification.json'
    preview = D/'Preview.json'
    audit = json.loads(verification.read_text('utf-8'))
    image_data = json.loads(preview.read_text('utf-8'))
    image = D/image_data['file']
    input_hash = audit['input_sha256']
    output_hash = audit['sha256']
    target = SOURCE.with_name(MODEL.name)
    assert digest(SOURCE) == digest(SNAPSHOT) == input_hash == image_data['input_sha256']
    assert digest(MODEL) == output_hash == image_data['model_sha256']
    assert digest(image) == image_data['image_sha256']
    assert all(not run['visible_intersections'] for run in audit['runs'])
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V36_', suffix='.tmp',delete=False) as f:
            temporary = target.parent/f.name
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(SOURCE) == input_hash and digest(temporary) == output_hash
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert target.read_bytes() == MODEL.read_bytes()
    installation = D/'Installation.json'
    write_json(installation, {'target':str(target),'input':str(SOURCE),
                              'input_sha256':input_hash,'sha256':output_hash,'game_load_checked':False})
    files = [MODEL,SNAPSHOT,verification,preview,image,installation,
             *[D/n for n in ('build_v36.py','render_v36.py','deliver_v36.py')]]
    manifest = D/'Manifest.json'
    hashes = {p.name:digest(p) for p in files}
    write_json(manifest, {'model':MODEL.name,'part_count':audit['part_count'],'files_sha256':hashes})
    archive = D/'Grozovoi_V36_Delivery.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for p in (*files,manifest):
            z.write(p,p.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and set(z.namelist()) == set(hashes)|{manifest.name}
        assert all(z.read(p.name) == p.read_bytes() for p in (*files,manifest))
    (D/'Rangefinder_Route_Inspection.png').unlink(missing_ok=True)
    print(target,output_hash,digest(archive),flush=True)


if __name__ == '__main__':
    deliver()
