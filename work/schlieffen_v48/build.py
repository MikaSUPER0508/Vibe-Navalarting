from live48 import *
from shapely.geometry import MultiPoint
cx=-.000004
x=2.9835
z=31.675475
za=27.601971
zi=z-.051356*(z-za)/(5.235-x)
def slab(a,b,c,d,y,Y):
 return orient(np.array([[cx+s*w,h,t] for s,w,t in [(1,c,d),(-1,c,d),(-1,a,b),(1,a,b)] for h in (y,Y)]))
def match(u,t):
 c=u.find('color');c.attrib.clear();c.attrib.update(t.find('color').attrib)
for i,s in [(240005,-1),(240006,1)]:
 v=verts(p[i])
 v[:4,0]=cx+s*x
 v[:4,2]=[zi,z,zi,z]
 r.mesh(i,orient(v[[0,2,1,3,5,7,4,6]]))
 match(r.edits[i],o[i])
r.mesh(12030,slab(5.183644,za,x,zi,22.179,22.378))
j=part(r,slab(x,zi,x,z,22.179,22.378),12030)
r.mesh(62008,slab(x,z,2.2455,31.880975,22.179,22.378))
iron=[]
for i,u in p.items():
 if min(abs(xyz(u)[1]-h) for h in [18.339,19.983,20.734])<.0001 and color(u) in ['786A5D','4B4B4B']:
  iron.append(i)
  if u.find('color').attrib!={'hex':'4B4B4B'}:
   r.edits[i]=clone(u);match(r.edits[i],p[154])
print(Counter((round(float(xyz(p[i])[1]),4),color(p[i])) for i in iron))
roof=[154,156]
for i in roof:
 r.edits[i]=clone(p[i]);r.edits[i].set('ignorePhysics','true');r.membership['0'].append(i)
vv=ng.mesh(p[230009])[0][7:13][:,[0,2]]-[cx,0]
a,b=vv[:2]
w=a[0]+(b[0]-a[0])*(32.01897-a[1])/(b[1]-a[1])
for a,b,c,d in [(3.0015,31.69497,1.60801,32.01897)]+[(*a,*b) for a,b in zip([(w,32.01897),*vv[1:]],vv[1:])]:
 u=make_child(p[154],r.next_id,slab(a,b,max(.0004,c),d,24.778,24.798),'4B4B4B')
 match(u,p[154]);u.set('ignorePhysics','true');roof.append(r.add(u))
out=K/'Schlieffen_V48.na'
f=r.commit(out)
rr=Revision(out)
for i in iron+roof:
 assert f[i].find('color').attrib=={'hex':'4B4B4B'}
 assert f[i].get('ignorePhysics')=='true' and '0' in memberships(rr,i),i
def poly(i):return MultiPoint(ng.mesh(f[i])[0][:,[0,2]]).convex_hull
from shapely.ops import unary_union
def union(ids):return unary_union([poly(i) for i in ids])
print('roof difference',union(roof).symmetric_difference(union([12245,12246,12247,230009])).area)
def check(a,b,y=None):
 v=verts(f[a]);t=verts(f[b])
 if y is not None:v[:,1]=t[:,1]=y
 ds=np.linalg.norm(v[:,None,:]-t,axis=2).min(1)
 print(a,b,ds.round(6))
 assert (ds<=.001).sum()>=2
for i,k in [(240005,30091),(240006,30098)]:
 check(i,k,22.378);check(i,j,22.378)
 assert poly(i).intersection(union([12030,j,62008,30090,k])).area<.00001
check(12030,j);check(j,62008);check(62008,30091);check(62008,30098)
for a,b in zip(roof,roof[1:]):
 if a!=roof[2]:check(a,b)
print(len(f),len(r.edits),sum(u.get('id')=='701' for u in f.values()))
from shapely.geometry import Point
def distance(v,a,b):
 d=b-a
 return np.linalg.norm(v-a-d*np.clip(np.dot(v-a,d)/np.dot(d,d),0,1))
for i,k in [(240005,30091),(240006,30098)]:
 for v in verts(f[i]):
  if v[2]<31:continue
  seg=[a for a in verts(f[k]) if abs(a[2]-z)<.0001 and abs(a[0])>2.98]
  t=sorted([a for a in verts(f[j]) if a[0]*v[0]>0 and a[1]>22.37],key=lambda a:a[2])
  end=v.copy();end[1]=22.378
  assert distance(end,*t)<.001
  if v[1]>23 and abs(v[2]-z)<.001:assert distance(v,*seg)<.001
 assert f[i].find('color').attrib==o[i].find('color').attrib
for v in verts(f[roof[3]]):
 if v[2]<32.02:assert distance(v,*[a for a in verts(f[roof[2]]) if a[2]>32 and abs(a[1]-v[1])<.001])<=.001
assert (SAVES/'Schlieffen_V47.na').read_bytes()==r.raw
dest=SAVES/out.name
if not dest.exists():
 with dest.open('xb') as fp:fp.write(out.read_bytes())
assert dest.read_bytes()==out.read_bytes()
print(dest, r.details['output_sha256'])
