from build import *
from overlaps import overlap
from flash import scan
from hashlib import sha256
def poly(i):return MultiPoint(verts(c[i])[:,[0,2]]).convex_hull
assert not staircheck(c) and not supports(c)[1]
changed=set(r.edits)|set(r.additions)
assert not overlap(c,changed)
side=[(i,j,a) for (i,j),a in scan(c).items() if i in changed or j in changed]
print('side',side[:10])
data={'source':str(SAVES/'Schlieffen_V42.na'),'groups':{k:len(v) for k,v in r.group.items()},'sha256':sha256(out.read_bytes()).hexdigest(),'count':len(c),'701':sum(u.get('id')=='701' for u in c.values()),'clipped':fix,'trim':trim,'rails':links,'decks':{},'side':side}
assert not any(color(u) in marks for u in c.values())
for name,(ids,q,block,y) in decks.items():
 a=unary_union([poly(i) for i in ids])
 assert a.intersection(block).area<1e-7 and a.difference(q.buffer(.00099)).area<1e-8 and q.difference(a.buffer(.00099)).area<1e-8
 assert all(c[i].get('ignorePhysics')=='true' and c[i].find('color').get('deckType')=='Wooden' and abs(verts(c[i])[:,1].min()-y)<.00001 for i in ids)
 data['decks'][name]=[a.area,ids]
wp={j:poly(j) for j in walls if j in c}
bad=[]
for k in fix:
 for i in fix[k]:
  a=poly(i)
  for j,b in wp.items():
   if levels(j)[0]<levels(k)[1] and levels(j)[1]>levels(k)[0] and a.intersection(b).area>.000001:bad.append((i,j))
assert not bad,bad
def ends(i,h):
 u=c[i];return stock(u,np.array([[0.,h,t] for t in np.rint(db[u.get('id')].reshape(-1,3)[:,2].min())*np.array([1,-1])]))
err=max(np.linalg.norm(ends(i,h)[:,None]-ends(j,h),axis=2).min() for chain in links for i,j in zip(chain,chain[1:]) for h in [0,1.0435])
assert err<.001
data['rail_max_mm']=err*1000
v=verts(c[1269])
dist=[]
for i in trim:
 for a in verts(c[i]):
  if a[1]>5.49 and abs(a[0])<14.1:dist.append(min(np.linalg.norm(v-a,axis=1)))
for i,j in [(1259,1269),(1268,1269),(1260,trim[0]),(1261,trim[1])]:
 dist.extend(sorted(np.linalg.norm(verts(c[i])[:,None]-verts(c[j]),axis=2).min(1))[:4])
assert max(dist)<.001,dist
data['trim_max_mm']=max(dist)*1000
print(data['count'],data['701'],err,max(dist),data['sha256'])
(K/'audit.json').write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding='utf8')
