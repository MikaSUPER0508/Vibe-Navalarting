from newcheck import *
from audit import sha,groups
file=Path('Schlieffen_V54.na')
assert sha('v53_base.na')==sha('Schlieffen_V53.na')
for i in set(q53)-set(changes['edits']):assert ET.tostring(q53[i])==ET.tostring(q[i])
for a,b in zip(groups('v53_base.na'),groups(file),strict=True):
 assert a[:3]==b[:3] and a[3]==[i for i in b[3] if i in q53] and set(b[3])<=q.keys()
assert set(q)-q53.keys()==set(groups(file)[-1][3])-set(groups('v53_base.na')[-1][3])
n=0;maxgap=0
for i,u in q.items():
 if i in extra and extra[i] not in ('flare','ventWeb') and not(extra[i]=='foot' and u.get('id')=='0'):assert u.get('ignorePhysics')=='true'
 if u.get('id')=='701':
  v,f=ng.mesh(u);gap=v[:4].mean(0)-v[4:].mean(0);normal=np.cross(v[3]-v[0],v[2]-v[1])
  assert gap[2]>0 and normal[2]*(normal@gap)>0 and ng.volume(v,f)>0,i
  n+=1
for a,k in [(43000,278317),(43172,278349)]:
 for j in range(13):
  w=ng.mesh(q[k+j])[0];v=ng.mesh(q[a+j])[0]
  maxgap=max(maxgap,np.linalg.norm(w[[2,3,6,7]]-v[[0,1,4,5]],axis=1).max())
  if j: maxgap=max(maxgap,np.linalg.norm(w[4:]-ng.mesh(q[k+j-1])[0][:4],axis=1).max())
assert maxgap<.001
oldslats=list(range(275374,275398))
adj={i:hits(i) for i in list(extra)+oldslats}
assert all(adj.values())
connected=set(q53)
for _ in range(10):connected.update(i for i in extra if set(adj[i])&connected)
assert connected==set(q)
vents=[i for i,u in q.items() if u.get('id')=='1148']
blocked=[]
for i in vents:
 u=q[i];r=ng.rotation(u.find('rotation'))*xyz(u,'scale')
 center=xyz(u)
 ids=keys[((lo<=center+[.4,.54,.4])&(hi>=center-[.4,.49,.4])).all(1)]
 for a in np.arange(24)*np.pi/12:
  pt=center+r@[.436*np.cos(a),.51,.436*np.sin(a)]
  for j in ids:
   hit=ng.ray_hits(pt,[0,-1,0],T[j])
   if len(hit) and hit[0]<1.035:blocked.append((int(i),int(j)))
assert not blocked
print('vent rays',len(vents),len(blocked),blocked[:5])
print('seams',maxgap,'count',n)
report=dict(sha=sha(file),parent=sha('v53_base.na'),parts=len(q),front701=n,groups=len(groups(file)),seam_max_m=maxgap,old_slats=23,old_screen=1,apertures=len(vents),intersections=blocked,contacts=adj,ray_count=len(vents)*24)
Path('check54.json').write_text(json.dumps(report,indent=2))


