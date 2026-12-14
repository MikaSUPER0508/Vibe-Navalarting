from info import *
import shapely as sh
m=survey_mesh(p)
for i,u in p.items():
 if color(u) in marks:
  a=r.edits[i]=clone(u);a.find('color').attrib.update(old[i].find('color').attrib)
def newrail(i,a,b,k):
 u=clone(r.edits[i]);u.set('id',k);d=b-a
 setv(u,'position',(a+b)/2);setv(u,'rotation',[(-np.degrees(np.arcsin(d[1]/np.linalg.norm(d))))%360,np.degrees(np.arctan2(d[0],d[2]))%360,0])
 setv(u,'scale',[*xyz(u,'scale')[:2],np.linalg.norm(d)/2])
 return r.add(u,memberships(r,i))
links=[]
for i,j in [(11910,10203),(10233,11888)]:
 a,b=posts(p[i])[-1],posts(p[j])[0]
 links.append([i,newrail(i,a,b,'1293'),j])
for s,start,end in [(1,274178,274182),(-1,274168,274164)]:
 pts=np.array([(4.22,22.586),(4.463,22.323),(4.656,22.244),(4.843,22.321),(4.920,22.508),(4.839,22.702),(4.615,22.948)])*[s,1]
 chain=[start]
 for a,b in zip(pts,pts[1:]):
  j=rail(r,a,b,20.729,xyz(p[start],'scale')[1]*1.0435)
  r.additions[j].find('color').attrib.update(p[start].find('color').attrib);r.additions[j].find('scale').set('x','0.6');chain.append(j)
 links.append(chain+[end])
# Split off the same 400 mm metal margin as the preceding bay.
trim=[]
for i in [1268,1269]:
 v=verts(p[i]);inside=v.copy();inside[:,0]-=np.sign(v[:,0])*.4
 r.mesh(i,inside)
 if i==1269:r.edits[i].find('color').attrib.update(old[i].find('color').attrib)
for s in [-1,1]:
 a=verts(p[1268])[[0,1,2,3,4,5,6,7]].copy()
 for j in range(8):
  w=abs(a[j,0]) if j not in [2,3] else 14.17005
  a[j,0]=s*w+(-.4 if s>0 and j%2==0 else .4 if s<0 and j%2 else 0)
  if j%4>1:a[j,1]=5.5
 trim.append(part(r,a,1261))
# align inner deck surface and the vertical edge of the trim at the intermediate elevation
for i in [1268,1269]:
 v=verts(r.edits[i]);ix=(v[:,2]>47)&(abs(v[:,1]-5.49)<.0001)
 v[ix,0]=np.sign(v[ix,0])*(14.1628+.00725*10/11-.4)
 r.mesh(i,v)
r.edits[1269].find('color').attrib.update(old[1269].find('color').attrib)
co=json.load(open('../schlieffen_v40/coamings.json'))
walls=set(map(int,co['edge_levels']))|set(co['returns'])
def footprint(i):return MultiPoint(verts(p[i])[:,[0,2]]).convex_hull
def clean(q):
 return sh.set_precision(q,.00001).buffer(.00009,join_style=2).buffer(-.00009,join_style=2).simplify(.00008)
def merge(q):return clean(unary_union(q))
def levels(i):return m[i][1][1],m[i][2][1]
def efficient(plan,y,top,ref,reuse=()):
 cells=[]
 for poly in polygon_parts(plan):
  if poly.area<.00002:continue
  for v in slab(poly.simplify(.00024),y,top):
   if ref==270104 and abs(v[4,2]+17.9944)<.0001 and abs(v[5,0]-v[4,0])<.0002:
    v[4:,2]+=.000115
    v[4:,0]=np.sign(v[4,0])*np.tile([4.52716,4.52701] if v[4,0]<0 else [4.52701,4.52716],2)
   for a in reversed(cells):
    if np.max(abs(a[:4]-v[4:]))>.00004:continue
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
fix={}
for i,u in p.items():
 if u.get('id')!='701' or i in walls or color(u) not in ['786A5D','6B777B','707B7F']:continue
 lo,hi=levels(i)
 if hi<10 or hi-lo>.45 or not any(abs(lo-y)<.0001 for y in [12.578,12.768,14.979,15.178,19.82,19.978,18.149,22.179,22.378,27.579,27.778]):continue
 q=footprint(i)
 if abs(q.area*(hi-lo)-ng.volume(*ng.mesh(u)))>.00001:continue
 obs=[footprint(j) for j in walls if j in m and levels(j)[0]<lo+.0001 and levels(j)[1]>hi and footprint(j).intersects(q)]
 if not obs:continue
 if abs(lo-15.178)<.0001 and color(u)=='786A5D':
  obs.extend(footprint(j) for j in [*range(230013,230020),*range(230037,230044)] if footprint(j).intersects(q))
 block=merge(obs)
 if block.intersection(q).area<.00001:continue
 plan=clean(q.difference(block.buffer(.00001,join_style=2)))
 if i in [270265,270266]:plan=plan.intersection(box(-10,-30,10,-22.3245))
 if plan.area<.001:print('covered',i);continue
 fix[i]=efficient(plan,lo,hi,i,[i])
print('trimmed',len(fix),sum(map(len,fix.values())))
for i,u in p.items():
 if color(u)=='786A5D' and abs(xyz(u)[1]-10.383)<.0001:r.mesh(i,verts(u)+[0,.003,0])
for i in [64000,64005,64010,64015]:
 u=r.edits[i]=clone(p[i]);setv(u,'position',xyz(u)-[np.sign(xyz(u)[0])*.002,0,0])
def surface(ids,y):
 return merge([footprint(i) if p[i].get('id')=='701' else section(m,[i],y-.003) for i in ids])
decks={}
def floor(name,ids,y,margin):
 q=surface(ids,y)
 obs=[i for i,(t,l,h) in m.items() if l[1]<y+.00999 and h[1]>y+.0001 and p[i].get('id') not in ['1299','1300','1301'] and box(*l[[0,2]],*h[[0,2]]).intersects(q)]
 block=merge([section(m,[i],y+.005) for i in obs])
 plan=clean(q.buffer(-margin,join_style=2).difference(block.buffer(.00035,join_style=2)))
 decks[name]=(efficient(plan,y,y+.01,62197),plan,block,y)
 print(name,len(decks[name][0]),plan.area)
for i in [230005,230007]:
 u=r.edits[i]=clone(p[i]);setv(u,'position',xyz(u)+[0,.0015,0])
floor('green',[11951,11952,230005,230007],10.378,.052)
floor('funnels',[i for i in m if abs(levels(i)[1]-18.334)<.00001 and color(p[i])=='707B7F'],18.334,.052)
floor('walk',[274320,274347],20.184,.025)
v=verts(p[62008]);v[v[:,2]<31.70,2]=31.695;r.mesh(62008,v)
for i in [230013,230037]:
 v=verts(r.edits[i]);sel=abs(abs(v[:,0])-5.56078)<.000001
 v[sel,0]=np.sign(v[sel,0])*5.5608;r.mesh(i,v)
out=K/'Schlieffen_V43.na'
c=r.commit(out)
print(len(c),len(r.edits),len(r.additions),staircheck(c))
supports(c)


