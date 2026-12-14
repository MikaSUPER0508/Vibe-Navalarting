from pathlib import Path
import os
import tempfile
import zipfile
from build_v32 import D, MODEL, BASE, PATH as LIVE, S, json

PACKAGE = D / 'Grozovoi_V32_Delivery.zip'
INSTALL = D / 'Installation.json'
MANIFEST = D / 'Manifest.json'


def deliver():
    verification = json.loads((D/'Verification.json').read_text('utf-8'))
    preview = json.loads((D/'Preview.json').read_text('utf-8'))
    geometry = json.loads((D/'Geometry.json').read_text('utf-8'))
    hydro = json.loads((D/'Hydrostatics.json').read_text('utf-8'))
    files = preview['files_sha256']
    digest = S.digest(MODEL)
    base_digest = S.digest(BASE)
    assert verification['sha256'] == preview['model_sha256'] == hydro['sha256'] == digest
    assert geometry['input_sha256'] == hydro['source_sha256'] == preview['input_sha256'] == base_digest
    assert all(S.digest(D/k)==v for k,v in files.items())
    assert S.digest(LIVE) == base_digest, 'V31 changed after the input snapshot'

    target = LIVE.with_name(MODEL.name)
    if target.exists():
        assert S.digest(target) == digest, f'The version already exists with other contents: {target}'
    else:
        with tempfile.NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V32_',
                                         suffix='.tmp',delete=False) as f:
            pending = Path(f.name)
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert S.digest(pending) == digest and S.digest(LIVE) == base_digest
            pending.rename(target)
        finally:
            pending.unlink(missing_ok=True)
    assert S.digest(target) == digest
    status={'target':str(target),'sha256':digest,'input':str(LIVE),
            'input_sha256':base_digest,'game_load_checked':False}
    INSTALL.write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding='utf-8')

    paths=[MODEL,BASE,INSTALL,*[D/k for k in files],
           *[D/name for name in (
               'README.md','Geometry.json','Hydrostatics.json','Verification.json','Preview.json',
               'Weapon_Plan.json','Prefab_Stats.json','Native_Meshes.npz','survey_v32.py',
               'weapons_v32.py','build_v32.py','platform_rails.py','hydro_v32.py','tune_v32.py',
               'extract_assets.py','check_v32.py','render_v32.py','deliver_v32.py')]]
    manifest={'model':MODEL.name,'parts':verification['total_parts'],
              'previews':list(files),'files_sha256':{p.name:S.digest(p) for p in paths}}
    MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    with zipfile.ZipFile(PACKAGE,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=8) as archive:
        for p in [*paths,MANIFEST]:
            archive.write(p,arcname=p.name)
    with zipfile.ZipFile(PACKAGE) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist())=={p.name for p in [*paths,MANIFEST]}
        assert all(archive.read(p.name)==p.read_bytes() for p in [*paths,MANIFEST])
    print(target)
    print(digest)
    print(PACKAGE,S.digest(PACKAGE))


if __name__=='__main__':deliver()

