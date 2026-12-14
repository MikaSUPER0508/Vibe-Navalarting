from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os
import shutil
import tempfile

from trim import BASE, CANDIDATE, HERE, LIVE, NAME, ROOT, SAVES, digest


def main():
    record = json.loads((HERE / 'verification.json').read_text(encoding='utf-8'))
    assert digest(LIVE) == digest(BASE) == record['input_sha256']
    assert digest(CANDIDATE) == record['installed_candidate_sha256']
    assert record['calm_level_heave_checks']
    target = SAVES / NAME
    if not target.exists():
        with tempfile.NamedTemporaryFile(dir=SAVES, prefix='ssn688_', suffix='.tmp', delete=False) as stream:
            temp = Path(stream.name)
            stream.write(CANDIDATE.read_bytes())
        try:
            assert digest(temp) == digest(CANDIDATE) and digest(LIVE) == record['input_sha256']
            os.rename(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target) == digest(CANDIDATE)

    out = ROOT / 'outputs/Los_Angeles_I_V6_6'
    out.mkdir(parents=True, exist_ok=True)
    for name in ('潜航配平说明.md', 'verification.json'):
        shutil.copyfile(HERE / name, out / name)
    content = {str(target.name): target, 'Original/' + LIVE.name: BASE,
               '潜航配平说明.md': out / '潜航配平说明.md', 'verification.json': out / 'verification.json',
               'Build/trim.py': HERE / 'trim.py', 'Build/heave_check.py': HERE / 'heave_check.py',
               'Build/deliver.py': HERE / 'deliver.py'}
    files = {k: digest(v) for k, v in content.items()}
    manifest = dict(source=str(LIVE), installed=str(target), game_build=26890371, parts=record['parts'],
                    game_runtime_trial=False, shaft_source='Current player save', files=files)
    archive = out / 'Los_Angeles_I_V6_6_Delivery.zip'
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=7) as pack:
        for name, path in content.items():
            pack.write(path, name)
        pack.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with ZipFile(archive) as pack:
        from hashlib import sha256
        assert pack.testzip() is None
        assert all(sha256(pack.read(k)).hexdigest() == v for k, v in files.items())
    print(target, digest(target), archive, sep='\n')


if __name__ == '__main__':
    main()
