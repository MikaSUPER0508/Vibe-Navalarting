from paint import *
Q=E.parse('paint.na').find('ship')
parts=Q.findall('part')
assert len(parts)==len(P)-28+len(add)+24==len(set(p.get('instanceId') for p in parts))
assert E.tostring(ship.find('partGroups'))==E.tostring(Q.find('partGroups'))
for p,q in zip(P[:11447]+P[11475:],parts):
 key=p.get('instanceId')
 if key in changes:
  assert not p.get('customPartId') and p.get('id')=='0'
  assert col(q)==changes[key][1]
  q.find('color').set('hex',col(p))
 assert E.tostring(p).strip()==E.tostring(q).strip(), key
vertices=[];gap=[];minimum=1
for q in Q.findall('part[@id="701"]'):
 assert q.get('ignorePhysics')=='true'
 v,f=g.mesh(q);vertices.append(v);assert g.volume(v,f)>0
 assert v[:4,2].mean()>v[4:,2].mean()
 for a,b,c in v[f[:2]]:assert np.cross(b-a,c-a)[2]>0
 for a,b,c in v[f[6:8] if v[0,0]>0 else f[4:6]]:
  pt=np.array([a+(b-a)*i/16+(c-a)*j/16 for i in range(17) for j in range(17-i)])
  err=[abs(x)-width(z,y) for x,y,z in pt]
  if min(err)<0 or max(err)>.2:print(q.get('instanceId'),v[0,2],min(err),max(err))
  minimum=min(minimum,min(err))
vv=np.array(vertices)
for group in nodes.values():
 if len(group)>1:
  ps=np.array([vv[i,j] for i,j in group]);gap.append(np.linalg.norm(ps[:,None]-ps,axis=2).max())
assert max(gap)<=.001
print('max gap',max(gap),'nodes',len(gap),'min offset',minimum)
print('parts',len(parts),'groups',len(Q.find('partGroups')))
for name in ['source.na','paint.na']:print(name,hashlib.sha256(Path(name).read_bytes()).hexdigest())


