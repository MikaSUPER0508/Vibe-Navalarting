from info import *
a=Revision(SAVES/'Schlieffen_V46.na');b=a.parts
print(len(b),len(p),len(set(p)&set(b)),len(a.raw),len(r.raw))
print('deleted',[(i,p[i].get('id')) for i in p.keys()-b.keys()][:25]);print('new',[(i,b[i].get('id'),xyz(b[i]).round(2).tolist()) for i in b.keys()-p.keys()][:25])
diff=[i for i in p.keys()&b.keys() if [(q.tag,q.attrib) for q in p[i].iter()]!=[(q.tag,q.attrib) for q in b[i].iter()]]
print('different',len(diff),diff[:15])
for i in diff[:2]:print(ET.tostring(b[i])[:200])
bad=[]
for i,u in b.items():
 if u.get('id')=='701':
  try:base.check_forward(i,*ng.mesh(u))
  except:bad.append(i)
print('bad',len(bad),bad[:20])
print('groups',[(k,len(v)) for k,v in a.group.items()])
(K/'live.na').write_bytes(a.raw)
