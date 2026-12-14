import json
import os
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from build_v41 import BASE, D, MODEL, SOURCE, digest, write_json
from render_v41 import PREVIEW


def deliver():
    check=D/'Verification.json'
    preview=D/'Preview.json'
    audit=json.loads(check.read_text('utf-8'))
    views=json.loads(preview.read_text('utf-8'))
    base_hash=audit['source_sha256']
    model_hash=audit['sha256']
    assert digest(SOURCE)==digest(BASE)==base_hash
    assert digest(MODEL)==views['sha256']==model_hash
    assert digest(PREVIEW)==views['image_sha256']
    assert not audit['contact_violations'] and not audit['rail_seating_violations']
    target=SOURCE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V41_',suffix='.tmp',delete=False) as file:
            temporary=target.parent/file.name
            file.write(MODEL.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        try:
            assert digest(temporary)==model_hash and digest(SOURCE)==base_hash
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert digest(target)==model_hash and digest(SOURCE)==base_hash
    installation=D/'Installation.json'
    write_json(installation,{'target':str(target),'input':str(SOURCE),'sha256':model_hash,
                             'input_sha256':base_hash,'part_count':audit['part_count'],'game_load_checked':False})
    files=[MODEL,BASE,PREVIEW,check,preview,installation,D/'Build.json',
           D/'build_v41.py',D/'check_v41.py',D/'render_v41.py',D/'deliver_v41.py',D/'survey_v41.py']
    manifest=D/'Manifest.json'
    write_json(manifest,{'model_sha256':model_hash,'sha256_by_file':{p.name:digest(p) for p in files}})
    archive=D/'Grozovoi_V41_Delivery.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=8) as package:
        for p in (*files,manifest):
            package.write(p,p.name)
    with ZipFile(archive) as package:
        assert package.testzip() is None
        assert all(p.read_bytes()==package.read(p.name) for p in (*files,manifest))
    print(target,model_hash,digest(archive),flush=True)


if __name__=='__main__':deliver()
