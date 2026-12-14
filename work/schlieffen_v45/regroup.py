from info import *
import hashlib,os,re
f=SAVES/'Schlieffen_V45.na'
a=Revision(f)
assert a.raw==(K/f.name).read_bytes()
ids=set(map(int,json.load(open('patches.json'))))
assert len(ids)==958 and all(a.parts[i].get('ignorePhysics')=='true' for i in ids)
folder=K/'group0';folder.mkdir(exist_ok=True)
backup=folder/'V45_before.na'
with backup.open('xb') as b:b.write(a.raw)
def replace(m):
 k=re.search(rb'hotkey="(\d+)"',m[1])[1].decode()
 values=[i for i in a.group[k] if i not in ids]
 if k=='0':values+=sorted(ids)
 return m[1]+','.join(map(str,values)).encode()+m[3]
raw=base.GROUP.sub(replace,a.raw)
def verify(path):
 c=Revision(path)
 assert c.raw==raw and base.GROUP.sub(b'',raw)==base.GROUP.sub(b'',a.raw)
 assert len(c.parts)==6217 and set(c.group)==set(a.group)
 for k,v in c.group.items():
  assert [i for i in v if i not in ids]==[i for i in a.group[k] if i not in ids]
  assert Counter(i for i in v if i in ids)==Counter(ids if k=='0' else [])
 for g in ET.fromstring(raw).findall('ship/partGroups/group'):assert int(g.get('primary')) not in ids
 for i,u in c.parts.items():
  if u.get('id')=='701':base.check_forward(i,*ng.mesh(u))
  if i in ids:assert u.get('ignorePhysics')=='true'
 print([(k,len(v)) for k,v in c.group.items()],hashlib.sha256(raw).hexdigest())
out=folder/f.name;out.write_bytes(raw);verify(out)
temp=f.with_suffix('.group0.tmp')
with temp.open('xb') as b:b.write(raw)
assert f.read_bytes()==backup.read_bytes()==a.raw
os.replace(temp,f);verify(f)
