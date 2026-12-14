from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import shutil

from build import HERE, OUT


def sha(data):
    return hashlib.sha256(data).hexdigest()


save = OUT/'Los_Angeles_I.na'
render = HERE/'delivery_render'
readbacks = [HERE/'verification.json', HERE/'native_audit.json',render/'Los_Angeles_I_render.json']
digest = sha(save.read_bytes())
for p in readbacks:
    assert json.loads(p.read_text(encoding='utf-8'))['sha256'] == digest
entries = {save.name: save, 'README.md': HERE/'README.md'}
for name in ('build.json','verification.json','native_audit.json'):
    entries['checks/'+name]=HERE/name
for name in ('study.py','sections.py','build.py','verify.py','views.json'):
    entries['rebuild/'+name]=HERE/name
for p in sorted(render.iterdir()):
    if p.name.startswith('Los_Angeles_I_'):
        entries['preview/'+p.name]=p
manifest = {name: sha(p.read_bytes()) for name,p in entries.items()}
bundle = OUT/'Los_Angeles_I_Delivery.zip'
with ZipFile(bundle,'w',compression=ZIP_DEFLATED,compresslevel=7) as zip:
    for name,p in entries.items():
        zip.write(p,name)
    zip.writestr('SHA256.json',json.dumps(manifest,indent=2))
with ZipFile(bundle) as zip:
    assert zip.testzip() is None
    assert all(sha(zip.read(name))==value for name,value in manifest.items())
shutil.copyfile(render/'Los_Angeles_I_three_quarter.png',OUT/'Los_Angeles_I_Preview.png')
print(bundle, bundle.stat().st_size, sha(bundle.read_bytes()), len(manifest))
