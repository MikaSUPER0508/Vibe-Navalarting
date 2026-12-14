import json,os
from tempfile import NamedTemporaryFile
from zipfile import ZipFile,ZIP_DEFLATED
from build_v44 import BASE,D,MODEL,SOURCE,digest,write_json
from render_v44 import IMAGE

def deliver():
    qa=D/'Verification.json'
    preview=D/'Preview.json'
    audit=json.loads(qa.read_text('utf-8'))
    views=json.loads(preview.read_text('utf-8'))
    budget=json.loads((D/'Detail_Budget.json').read_text('utf-8'))
    assert digest(SOURCE)==digest(BASE)==audit['input_sha256']
    assert digest(MODEL)==audit['sha256']==views['sha256'] and digest(IMAGE)==views['image_sha256']
    assert audit['sha256']==budget['sha256'] and audit['parts']==budget['v44_part_count']
    assert audit['parts']+budget['estimated_additions']<=4500
    target=SOURCE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V44_',suffix='.tmp',delete=False) as f:
            temporary=target.parent/f.name
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(temporary)==audit['sha256'] and digest(SOURCE)==audit['input_sha256']
            temporary.rename(target)
        finally:
            temporary.unlink(missing_ok=True)
    assert target.read_bytes()==MODEL.read_bytes()
    install=D/'Installation.json'
    write_json(install,{'target':str(target),'source':str(SOURCE),'sha256':audit['sha256'],
                        'input_sha256':audit['input_sha256'],'part_count':audit['parts'],'game_load_checked':False})
    files=[MODEL,BASE,IMAGE,qa,preview,install,D/'build_v44.py',D/'render_v44.py',D/'deliver_v44.py',
           D/'review_v44.py',D/'detail_survey.py',D/'Detail_Survey.json',D/'Detail_Budget.json',D/'OBJ_细节核对.md']
    manifest=D/'Manifest.json'
    write_json(manifest,{'sha256_by_file':{p.name:digest(p) for p in files}})
    archive=D/'Grozovoi_V44_Delivery.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for f in (*files,manifest):
            z.write(f,f.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(z.read(f.name)==f.read_bytes() for f in (*files,manifest))
    print(target,audit['sha256'],digest(archive),flush=True)

if __name__=='__main__':deliver()
