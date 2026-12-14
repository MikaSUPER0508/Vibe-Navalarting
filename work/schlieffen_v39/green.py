from common39 import *
r=Revision(marked)
p=r.parts
def section_v(x,z,lo=27.579,hi=30.177):
 return [[s*x,y,z] for y in (lo,hi) for s in (-1,1)]
nodes=[(.831,29.8095),(.636,30.1005),(.345,30.2955),(.0001,30.3645)]
chain=[12354]
for j,(a,b) in enumerate(zip(nodes,nodes[1:])):
 i=230011 if j==0 else r.next_id
 v=np.array(section_v(*b)+section_v(*a))
 u=ng.make_vertex_hull(i,v,color='6B777B',armor=16,decimals=8)
 if not j:r.edits[i]=u
 else:r.add(u,memberships(r,230011))
 chain.append(i)
v=verts(p[12354])
v[v[:,1]<28,1]=27.579
r.mesh(12354,v)
inside=(.831+(29.8095-29.781)*(2.588375-.831)/(29.8095-25.4475),29.781)
for i in [62053,62055,62054,62056,270538,12345]:
 v=verts(p[i])
 for q in v:
  if q[2]<29:continue
  x,z=min([(29.78935,inside),(29.813795,nodes[0]),(29.89394,(.945,29.9745)),(29.862635,(.919,29.946))],key=lambda a:abs(q[2]-a[0]))[1]
  q[0]=x*np.sign(q[0]);q[2]=z
 if i==62054:v=v[[4,0,6,2,5,1,7,3]]
 if i==62056:v=v[[1,5,3,7,0,4,2,6]]
 r.mesh(i,v)
restore(r,'00FF00')
c=r.commit(green)
pairs=[(a,b,4) for a,b in zip(chain,chain[1:])]+[(12345,270538,4)]
for i,j in [(62053,62051),(62055,62057)]:
 pairs.extend([(i,j,4),(i+1,j+1,4),(i,i+1,4),(i,230011,1),(i,12345,2)])
gaps(c,pairs,'green_seams')
print(chain)
