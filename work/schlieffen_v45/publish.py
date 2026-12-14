from info import *
import hashlib,shutil
src=SAVES/'Schlieffen_V44.na'
assert src.read_bytes()==r.raw
out=K/'Schlieffen_V45.na'
d=json.loads((K/'audit.json').read_text(encoding='utf8'))
assert hashlib.sha256(out.read_bytes()).hexdigest()==d['sha256']
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as f:f.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
print(dest,len(Revision(dest).parts))


