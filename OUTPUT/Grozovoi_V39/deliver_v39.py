import json
import os
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from build_v39 import BASE, D, MODEL, SOURCE, digest, write_json
from render_v39 import IMAGE


def deliver():
    check = D / 'Verification.json'
    preview = D / 'Preview.json'
    audit = json.loads(check.read_text(encoding='utf-8'))
    views = json.loads(preview.read_text(encoding='utf-8'))
    original_hash = audit['input_sha256']
    model_hash = audit['sha256']
    assert digest(SOURCE) == digest(BASE) == original_hash
    assert digest(MODEL) == views['model_sha256'] == model_hash
    assert digest(IMAGE) == views['image_sha256']

    target = SOURCE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V39_', suffix='.tmp', delete=False) as file:
            temporary = target.parent / file.name
            file.write(MODEL.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        try:
            assert digest(SOURCE) == original_hash and digest(temporary) == model_hash
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert digest(target) == model_hash
    assert digest(SOURCE) == original_hash

    installation = D / 'Installation.json'
    write_json(installation, {
        'target': str(target),
        'input': str(SOURCE),
        'sha256': model_hash,
        'input_sha256': original_hash,
        'game_load_checked': False,
    })
    files = [
        MODEL, BASE, IMAGE, preview, check, installation, D / 'Build.json',
        D / 'build_v39.py', D / 'source_v39.py', D / 'check_v39.py', D / 'render_v39.py',
        D / 'deliver_v39.py', D / 'Stock_Deck_Fittings.npz',
        D / 'Weapon_Render_Meshes.npz', D / 'User_Fittings_Meshes.npz',
    ]
    file_hashes = {path.name: digest(path) for path in files}
    manifest = D / 'Manifest.json'
    write_json(manifest, {'model_sha256': model_hash, 'sha256_by_file': file_hashes})
    archive = D / 'Grozovoi_V39_Delivery.zip'
    with ZipFile(archive, 'w', compression=ZIP_DEFLATED, compresslevel=8) as package:
        for path in (*files, manifest):
            package.write(path, path.name)
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert set(package.namelist()) == {*file_hashes, manifest.name}
        assert all(path.read_bytes() == package.read(path.name) for path in (*files, manifest))
    print(json.dumps({'save': str(target), 'sha256': model_hash, 'archive_sha256': digest(archive)}, ensure_ascii=False))


if __name__ == '__main__':
    deliver()
