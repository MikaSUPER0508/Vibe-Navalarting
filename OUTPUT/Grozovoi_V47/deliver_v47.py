from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os

from build_v47 import BASE, D, LIVE, MODEL, SHA, PART_LIMIT, digest, write_json
from render_v47 import IMAGE


def deliver():
    qa_path=D/'Verification.json'
    image_meta=D/'Preview.json'
    qa=json.loads(qa_path.read_text('utf-8'))
    preview=json.loads(image_meta.read_text('utf-8'))
    assert digest(BASE)==digest(LIVE)==SHA==qa['input_sha256']
    assert digest(MODEL)==qa['sha256']==preview['sha256']
    assert digest(IMAGE)==preview['image_sha256'] and qa['parts']==PART_LIMIT
    target=LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V47_',suffix='.tmp',delete=False) as handle:
            temporary=Path(handle.name)
            handle.write(MODEL.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
        try:
            assert digest(LIVE)==SHA and digest(temporary)==qa['sha256']
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert digest(target)==qa['sha256']
    receipt=D/'Installation.json'
    write_json(receipt,{'target':str(target),'input_path':str(LIVE),'input_sha256':SHA,'sha256':qa['sha256'],
                        'parts':qa['parts'],'game_load_checked':False})
    bundle=D/'Grozovoi_V47_Delivery.zip'
    members=[MODEL,BASE,IMAGE,qa_path,image_meta,receipt,D/'build_v47.py',D/'finalize_v47.py',D/'render_v47.py']
    with ZipFile(bundle,'w',ZIP_DEFLATED,compresslevel=8) as z:
        for f in members:
            z.write(f,f.name)
    with ZipFile(bundle) as z:
        assert z.testzip() is None and all(z.read(f.name)==f.read_bytes() for f in members)
    print(target,qa['sha256'],digest(bundle),flush=True)

if __name__=='__main__':
    deliver()

