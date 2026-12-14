from build import *
from shapely.geometry import Polygon
from shapely.ops import unary_union
F={i:verts(u) for i,u in f.items() if u.get('id')=='701'}
gaps=[]
for i,j in pairs.items():
 for n,side in [(i,0),(j,1)]:
  gaps.extend(np.linalg.norm(F[n][side::2]-V[i][side::2],axis=1))
  assert p[i].find('color').attrib==f[n].find('color').attrib
for i in rings:
 for a in range(i,i+36):
  v=F[a];w=F[i+(a+1-i)%36]
  assert abs(v[:,1].min()-2.7)<.000001
  gaps.extend(sorted(np.linalg.norm(v[:,None]-w,axis=2).min(1))[:4])
  assert np.max(abs(v[:,[0,2]]-V[a][:,[0,2]]))<.00001
  assert abs(v[:,1].max()-V[a][:,1].max())<.00001
print('max gap',max(gaps));assert max(gaps)<.001
def cross(ids,z,vs):
 shapes=[]
 for i in ids:
  v=vs[i]
  if v[4,2]<z<v[0,2]:
   t=(z-v[4,2])/(v[0,2]-v[4,2])
   q=v[4:,:2]+t[:,None]*(v[:4,:2]-v[4:,:2])
   shapes.append(Polygon(q[[0,1,3,2]]))
 return unary_union(shapes)
shell=low+[pairs[i] for i in low]
import shapely
def exact(ids,z):
 polys=[]
 for i in ids:
  v=F[i]
  if v[:,2].min()<z<v[:,2].max():
   pts=[]
   for a,b in edges:
    if (v[a,2]<z)!=(v[b,2]<z):
     pts.append(v[a,:2]+(z-v[a,2])/(v[b,2]-v[a,2])*(v[b,:2]-v[a,:2]))
   polys.append(shapely.MultiPoint(pts).convex_hull)
 return unary_union(polys)
edges=[(0,1),(2,3),(4,5),(6,7),(0,2),(1,3),(4,6),(5,7),(0,4),(1,5),(2,6),(3,7)]
clear=100
for z in np.linspace(-93.38,84.92,290):
 box=exact(pieces,z).buffer(.000001)
 if box.geom_type!='Polygon' or len(box.interiors)!=1:print(z,box.geom_type, len(getattr(box,'interiors',[])));break
 h=exact(shell,z);clear=min(clear,h.distance(box))
 if h.intersection(box).area>.00001:print('clash',z);break
print('clear',clear)
# deck coverage
def upward(ids,source):
 shapes=[]
 for i in ids:
  v=source[i]
  if v[:,1].max()<2.81 or v[:,1].min()>8.1:continue
  shapes.append(shapely.MultiPoint(v[:,[0,2]]).convex_hull)
 return unary_union(shapes)
for lo,hi in [(5.38,5.51),(7.72,7.8)]:
 a=upward([i for i in upper if lo<V[i][:,1].max()<hi],V)
 b=upward([i for i in F if F[i][:,1].min()>lo and F[i][:,1].min()<hi+.1],F)
 print('deck gap',a.difference(b).intersection(shapely.box(-6.75,-94,6.75,88)).bounds,a.difference(b).intersection(shapely.box(-6.75,-94,6.75,88)).area)
print('physics',Counter(f[i].get('ignorePhysics') for i in pieces))
for lo,hi in [(5.38,5.51),(7.72,7.8)]:
 a=upward([i for i in upper if lo<V[i][:,1].max()<hi],V)
 b=upward([i for i in F if F[i][:,1].min()>lo],F)
 d=a.intersection(shapely.box(-6.75,-94,6.75,88)).difference(b.buffer(.0001))
 print('visible',d.area,d.bounds)
for z in [84.95,85.2,85.34,86.9,87.02]:
 b=exact(pieces,z).buffer(.000001);print(z,b.geom_type,len(getattr(b,'interiors',[])),b.distance(exact(shell,z)))
print([(i,p[i].find('armor').attrib,f[pairs[i]].find('armor').attrib) for i in [685,392,911]])
print(Counter((p[i].find('armor').get('value'),f[j].find('armor').get('value'))for i,j in pairs.items()))
from scipy.spatial import cKDTree
pts=np.vstack([F[i] for i in pieces])
tree=cKDTree(pts)
print('singletons',[(v.tolist())for v in pts if len(tree.query_ball_point(v,.001))==1][:6])
print('external',[(i,V[i].min(0),V[i].max(0)) for i in upper if np.ptp(V[i][:,1])>2.5][:5])
print('physical paint',[(i,f[i].attrib) for i in [154,156]])
print('701',len(F))
