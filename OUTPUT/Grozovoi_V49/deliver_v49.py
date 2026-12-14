import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from build_v49 import BASE, D, LIMIT, LIVE, MODEL, SHA, digest, write_json
from inspect_v49 import IMAGE


def publish():
    verification = D / 'Verification.json'
    preview = D / 'Preview.json'
    check = json.loads(verification.read_text(encoding='utf-8'))
    view = json.loads(preview.read_text(encoding='utf-8'))
    assert digest(LIVE) == digest(BASE) == SHA == check['input_sha256']
    assert digest(MODEL) == check['sha256'] == view['sha256']
    assert digest(IMAGE) == view['image_sha256'] and check['parts'] <= LIMIT
    target = LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V49_',
                                suffix='.tmp', delete=False) as file:
            temp = Path(file.name)
            file.write(MODEL.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        try:
            assert digest(LIVE) == SHA and digest(temp) == check['sha256']
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target) == check['sha256']
    receipt = D / 'Installation.json'
    write_json(receipt, {'target': str(target), 'sha256': check['sha256'], 'input_path': str(LIVE),
                         'input_sha256': SHA, 'parts': check['parts'], 'game_load_checked': False})
    archive = D / 'Grozovoi_V49_Delivery.zip'
    artifacts = [MODEL, BASE, IMAGE, verification, preview, receipt, D / 'Construction.json',
                 D / 'build_v49.py', D / 'inspect_v49.py', D / 'deliver_v49.py']
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=8) as bundle:
        for f in artifacts:
            bundle.write(f, f.name)
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert all(bundle.read(f.name) == f.read_bytes() for f in artifacts)
    print(target, check['sha256'], digest(archive))


if __name__ == '__main__':
    publish()
