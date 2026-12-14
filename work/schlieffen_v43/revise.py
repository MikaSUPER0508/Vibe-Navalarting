from pathlib import Path
f=Path('build.py')
s=f.read_text().replace('block.buffer(-.00012,join_style=2)','block.buffer(.00001,join_style=2)').replace('block=merge(obs)','''if abs(lo-15.178)<.0001 and color(u)=='786A5D':
  obs.extend(footprint(j) for j in [*range(230013,230020),*range(230037,230044)] if footprint(j).intersects(q))
 block=merge(obs)''')
s=s.replace('fix={}','''def efficient(plan,y,top,ref,reuse=()):
 cells=[]
 for poly in polygon_parts(plan):
  if poly.area<.00002:continue
  for v in slab(poly.simplify(.00024),y,top):
   for a in reversed(cells):
    if np.max(abs(a[:4]-v[4:]))>.00001:continue
    weight=(v[0,2]-a[0,2])/(v[0,2]-a[4,2])
    if np.max(abs(a[:4]-weight*a[4:]-(1-weight)*v[:4]))<.00005:
     a[:4]=v[:4];break
   else:cells.append(v)
 ids=[]
 for v in sorted(cells,key=lambda v:-np.ptp(v[:,2])*np.ptp(v[:,0])):
  if not ids and reuse:
   i=ref;r.mesh(i,v)
  else:i=part(r,v,ref)
  ids.append(i)
 assert ids
 return ids
fix={}''').replace('lay(r,plan,','efficient(plan,')
f.write_text(s)
