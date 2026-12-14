from pathlib import Path
import os
import tempfile
import zipfile
from build_v30 import D, MODEL, BASE, LIVE, S, json

PACKAGE = D / 'Grozovoi_V30_Delivery.zip'
VERIFICATION = D / 'Verification.json'
PREVIEW = D / 'Preview.json'
INSTALL = D / 'Installation.json'
MANIFEST = D / 'Manifest.json'


def deliver():
    verification = json.loads(VERIFICATION.read_text('utf-8'))
    preview = json.loads(PREVIEW.read_text('utf-8'))
    image = D / preview['file']
    payload = MODEL.read_bytes()
    digest = S.digest(MODEL)
    base_digest = S.digest(BASE)
    assert verification['sha256'] == preview['model_sha256'] == digest
    assert verification['input_sha256'] == preview['input_sha256'] == base_digest
    assert S.digest(image) == preview['image_sha256']
    assert S.digest(LIVE) == base_digest, 'V29 changed after the input snapshot'

    target = LIVE.with_name(MODEL.name)
    if target.exists():
        assert S.digest(target) == digest, f'The version already exists with other contents: {target}'
    else:
        with tempfile.NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V30_',
                                         suffix='.tmp', delete=False) as tmp:
            write_path = Path(tmp.name)
            tmp.write(payload)
            tmp.flush()
            os.fsync(tmp.fileno())
        try:
            assert S.digest(write_path) == digest and S.digest(LIVE) == base_digest
            write_path.rename(target)
        finally:
            write_path.unlink(missing_ok=True)
    assert S.digest(target) == digest and S.digest(LIVE) == base_digest
    status = {'target': str(target), 'sha256': digest, 'input': str(LIVE),
              'input_sha256': base_digest, 'game_load_checked': False}
    INSTALL.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')

    paths = [MODEL, BASE, VERIFICATION, PREVIEW, image, INSTALL, D/'README.md', D/'Build.json',
             D/'build_v30.py', D/'extract_bollards.py', D/'check_v30.py', D/'render_v30.py',
             D/'deliver_v30.py', D/'Bollard_Meshes.npz']
    manifest = {'model': MODEL.name,'parts': verification['total_parts'],
                'preview': image.name,'files_sha256': {p.name: S.digest(p) for p in paths}}
    MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    with zipfile.ZipFile(PACKAGE,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as archive:
        for path in [*paths,MANIFEST]:
            archive.write(path,arcname=path.name)
    with zipfile.ZipFile(PACKAGE) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {p.name for p in [*paths,MANIFEST]}
        for path in [*paths,MANIFEST]:
            assert archive.read(path.name) == path.read_bytes(), path
    print(target)
    print(digest)
    print(PACKAGE,S.digest(PACKAGE))


if __name__ == '__main__':
    deliver()


