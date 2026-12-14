from current import *
import hashlib
name='Schlieffen_V52.3.na'
src=SAVES/'Schlieffen_V52.2.na'
dest=SAVES/name
assert src.read_bytes()==r.raw
data=(D/name).read_bytes()
ck=json.load(open('Schlieffen_V52.3_check.json',encoding='utf8'))
assert hashlib.sha256(data).hexdigest()==ck['output_sha256']
rr=Revision(D/name)
assert len(rr.parts)==len(p) and rr.group==r.group
for i,u in rr.parts.items():
 if u.get('id')=='701':base.check_forward(i,*ng.mesh(u))
 if i not in ck['changed']:assert ET.tostring(u)==ET.tostring(p[i])
print(len(ck['changed']),sum(u.get('id')=='701' for u in p.values()),sum(u.get('ignorePhysics') is None for u in p.values()))
if not dest.exists():
 with dest.open('xb') as fp:fp.write(data)
assert dest.read_bytes()==data
print(dest)
