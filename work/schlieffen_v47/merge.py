from info import *
f=K/'Schlieffen_V47.na';orig=Revision(f);cur=Revision(K/'live.na');c=orig.parts
assert cur.raw==(SAVES/'Schlieffen_V46.na').read_bytes() and cur.parts.keys()==p.keys()
for i in c.keys()&p.keys():
 if p[i].get('id')=='318' and ET.tostring(c[i])!=ET.tostring(p[i]):
  u=cur.edits[i]=clone(cur.parts[i])
  for key in ['position','scale']:setv(u,key,xyz(c[i],key))
cur.removed.update(p.keys()-c.keys())
for i in sorted(c.keys()-p.keys()):
 cur.add(clone(c[i]),memberships(orig,i),iid=i)
assert len(cur.additions)==399 and len(cur.removed)==14
cur.commit(f)
