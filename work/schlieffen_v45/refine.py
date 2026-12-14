from pathlib import Path
f=Path('field.py');s=f.read_text().replace('for k,a in layers:',"for k,a in sorted(layers,key=lambda x:{4:0,1:1,2:2}[x[0]]):")
s=s.replace('(-15.7,8.1),(18.8,1.69)','(-15.7,8.1),(3.6,6.0),(14.8,3.0),(18.8,1.69)').replace('(14.2,1.26))','(14.2,1.26))')
s=s.replace('  add(2,(-20.4,8),(-5.1,8),(3.6,6.0),(17.3,6.0),(20.35,3.13),(26.64,1.26),(14.2,1.26))','  add(2,(-20.4,8),(-5.1,8),(3.6,6.0),(17.3,6.0),(20.35,3.13),(26.64,1.26),(14.2,1.26))')
f.write_text(s)
f=Path('build.py');s=f.read_text()
s=s.replace('def put(i,s,k,q,abc):','''def put(i,s,k,q,abc):
 if q.area<.006:return
 exact=abc.ndim==3''').replace(' x=np.c_[a,np.ones(4)]@abc',''' if exact:
  orig=abc.reshape(-1,3)
  I=np.linalg.norm(a[:,None]-orig[None,:,[2,1]],axis=2).argmin(1)
  x=orig[I,0];diag=[u for u in abc[0] if np.min(np.linalg.norm(abc[1]-u,axis=1))<1e-7]
 else:x=np.c_[a,np.ones(4)]@abc''').replace('if abs(a[b,1]','if exact and min(np.linalg.norm(orig[I[b]]-point) for point in diag)>.00001:continue\n   if abs(a[b,1]')
s=s.replace('  if j>=6','''  if j>=6''').replace('  if 131<ts','''  if color(u)=='6F7275' and ts[:,:,1].mean()<12:
   if abs(ts[:,:,0].mean())<abs(xyz(u)[0]):continue
  if 131<ts''')
s=s.replace('  if ts[:,:,0].mean()*s<-.01:continue','''  if ts[:,:,0].mean()*s<-.01:continue
  if 131<xyz(u)[2]<137 and 5.5<xyz(u)[1]<8.55:
   if max(abs(v[:,0])) < 3.08-.23*(xyz(u)[2]-134)+.36*(xyz(u)[1]-6.5)-.26:continue''')
s=s.replace('   if flat:plans','''   if not flat and abs(q.area-face.area)<.00000001 and face.geom_type=='Polygon' and len(face.exterior.coords)==5 and abs(face.convex_hull.area-face.area)<1e-8 and q.area>.015:
    plans.append((s,k,face,ts,ratio))
   elif flat:plans''')
s=s.replace(' k=score.most_common()[0][0]',''' costs=Counter()
 for s,m,g,abc,ratio in plans:
  if g.area*ratio>.012:costs[m]+=1
 k=max(score,key=lambda z:score[z]/sum(score.values())+.4*costs[z])''')
s=s.replace('  for q in divide(g):put(i,s,m,q,abc)','''  if abc.ndim==3:
   n=len(patches);put(i,s,m,g,abc)
   if n==len(patches):
    for t in abc:put(i,s,m,Polygon(t[:,[2,1]]),np.linalg.solve(np.c_[t[:,[2,1]],np.ones(3)],t[:,0]))
  else:
   for q in divide(g):put(i,s,m,q,abc)''')
f.write_text(s)
