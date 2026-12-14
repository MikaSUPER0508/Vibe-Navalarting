from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
import json
import os

from build_v48 import BASE,D,LIVE,MODEL,SHA,LIMIT,digest,write_json
from render_v48 import IMAGE


def publish():
    verification=D/'Verification.json'
    preview=D/'Preview.json'
    check=json.loads(verification.read_text('utf-8'))
    view=json.loads(preview.read_text('utf-8'))
    assert digest(LIVE)==digest(BASE)==SHA==check['input_sha256']
    assert digest(MODEL)==check['sha256']==view['sha256']
    assert digest(IMAGE)==view['image_sha256'] and check['parts']<=LIMIT
    target=LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V48_',suffix='.tmp',delete=False) as file:
            temp=Path(file.name)
            file.write(MODEL.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        try:
            assert digest(LIVE)==SHA and digest(temp)==check['sha256']
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target)==check['sha256']
    receipt=D/'Installation.json'
    write_json(receipt,{'target':str(target),'sha256':check['sha256'],'input_path':str(LIVE),
                        'input_sha256':SHA,'parts':check['parts'],'game_load_checked':False})
    archive=D/'Grozovoi_V48_Delivery.zip'
    members=[MODEL,BASE,IMAGE,verification,preview,receipt,D/'build_v48.py',D/'extras_v48.py',
             D/'finalize_v48.py',D/'render_v48.py',D/'Native_Extras.npz']
    with ZipFile(archive,'w',ZIP_DEFLATED,compresslevel=8) as z:
        for f in members:
            z.write(f,f.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(z.read(f.name)==f.read_bytes() for f in members)
    print(target,check['sha256'],digest(archive),flush=True)

if __name__=='__main__':
    publish()

