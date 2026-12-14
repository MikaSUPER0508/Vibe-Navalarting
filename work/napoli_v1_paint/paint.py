from shape import *
import re,hashlib,json
B,N,W,R='49657D','1D2537','D9D9D5','953A36'
cloud=np.load('cloud.npz');x,y,h=cloud['p'].T;r,gr,b=cloud['rgb'].astype(int).T
j=(abs(cloud['n'][:,0])>.42)&(y>5.9)&(y<41)&(abs(h)<81)
ix=((h[j]+83)*2).astype(int)*90+(y[j]*2).astype(int)
lab=np.where(r[j]>154,2,np.where(b[j]<78,1,0))
hist=np.bincount(ix*3+lab,minlength=336*90*3).reshape(336,90,3)
def upper(h,y):
 i=int((h+83)*2);k=int(y*2)
 if not (3<i<332 and 3<k<86):return B
 a=hist[i-2:i+3,k-2:k+3].sum((0,1))
 return [B,N,W][(a*[1.15,1,1.45]).argmax()]
changes={};add=[]
for i,p in enumerate(P):
 if 11447<=i<=11474:continue
 if p.get('id')!='0' or p.get('customPartId'):continue
 c=col(p);t=c
 x,y,h=[float(p.find('position').get(k)) for k in 'xyz']
 if abs(x)<6 and (0<h<13 or -32<h<-17) and y>=11:continue
 if hull(i,p) and c=='8C9696':
  t=B
  if h>=105 or h>=99 and y<3.2 or -111<h<-87 and 2.16<y<3.94 or -111<h<-93 and 1.16<y<2.16 or -99<h<-93 and y<1.16:t=W
  if 39<h<81 and 4.238<y<5.508 or 33<h<45 and 5.508<y<6.204:t=N
  if -74<h<-63 and y>=3.94:t=W
 elif c in ['787878','503C29'] and abs(y)<.26:t='272933'
 elif c=='5A4843' and y<0:t='654C3D'
 elif c=='919191' and h>74 and y>6.1:t=W
 elif c=='5D2E23' and h>74 and y>6.15:t=R
 elif c=='6E6355' and h<-70:t='826D59'
 elif c=='505050' and y>=6.1:t='39414A'
 elif c=='8C9696' and y>3.9:t=upper(h,y)
 elif c=='6F6F6F' and y>4:t='46596A'
 elif c=='4D5050' and y>5:t='343E48'
 if t!=c:changes[p.get('instanceId')]=[c,t]
def width(z,y):
 a=np.floor((z+3)/6)*6-3
 def at(k):
  q=D[k];s=sorted(q);return np.interp(y,s,[q[i] for i in s])
 return at(a)+(at(a+6)-at(a))*(z-a)/6
def ribbon(color,rows):
 for s in [1,-1]:
  seg=[];offset=np.zeros(len(rows))
  for k,(a,b) in enumerate(zip(rows,rows[1:])):
   points=np.array([[z,y] for z,l,u in [b,a] for y in [u,l]])
   xs=np.array([width(z,y) for z,y in points])
   # sample both triangles of the external face
   err=[]
   for ids in ([[0,3,1],[3,0,2]] if s==1 else [[2,0,3],[3,0,1]]):
    w=np.array([(i,j,8-i-j) for i in range(9) for j in range(9-i)])/8
    err.extend(np.array([width(z,y) for z,y in w@points[ids]])-w@xs[ids])
   offset[k:k+2]=np.maximum(offset[k:k+2],max(err)+.009)
   seg.append((points,xs))
  for k,(pts,xs) in enumerate(seg):
   vv=[]
   for j,((z,y),x) in enumerate(zip(pts,xs)):
    d=offset[k+int(j<2)]
    for e in [1,-1]:vv.append([s*(x+(d if e==s else -.055)),y,z])
   add.append(g.make_vertex_hull(13968+len(add),vv,color,physics=False,decimals=6))
ribbon(N,[(-73.5,1.3,2.58),(-69,.55,2.83),(-65,1.54,4.23),(-63,1.94,6.19),(-57,2.21,6.19),(-51,.26,2.65),(-45,1.1,5.5),(-39,1.75,6.19),(-35,1.22,6.19),(-30,.26,.59),(-28,.25,6.19),(-26,5.95,6.19)])
ribbon(N,[(-23,2.7,6.19),(-17,.26,6.19),(-16.4,6,6.19)])
ribbon(N,[(-14,.26,.46),(-9,.26,2.3),(-3,.26,5.2),(3,2.25,6.19),(9,2.65,6.19),(15,3.4,6.19),(21,5.9,6.19)])
ribbon(W,[(13,.26,.45),(21,.26,4.3),(25,1.69,5.48),(28,2.24,6.19),(31,6,6.19)])
ribbon(N,[(31,6,6.19),(33,4.8,6.19),(39,4.238,5.508)])
ribbon(N,[(34,4.12,4.23),(39,2.14,4.238),(45,3,4.238),(51,3.7,4.238),(57,3.15,4.238),(63,2.6,4.238),(66,1.55,4.238),(69,3.46,4.238),(75,3.04,4.238),(81,3.18,4.238)])
ribbon(N,[(75,3.01,3.04),(81,.38,3.18),(83,3.02,3.2)])
ribbon(N,[(81,3.18,4.238),(83,3.2,4.238),(84,4.1,4.238)])
ribbon(N,[(81,4.238,5.508),(84,4.238,5.508),(86,5.36,5.508)])
ribbon(W,[(-117,3.73,3.94),(-111,1.16,3.94)])
ribbon(W,[(-93,.26,2.16),(-87,.26,2.16),(-81,.26,.43)])

ribbon(W,[(95,.26,.46),(97,.26,2.1),(99,.26,3.2)])
for lo,hi in zip([3.2,4.238,4.872,5.508,6.028],[4.238,4.872,5.508,6.028,6.204]):
 for s in [1,-1]:
  vv=[]
  for edge in (0,1):
   for y in [hi,lo]:
    z=99+(y-3.2)*1.4 if edge else 105
    for e in [1,-1]:vv.append([s*(width(z,y)+(.023 if e==s else -.04)),y,z])
  add.append(g.make_vertex_hull(13968+len(add),vv,W,physics=False,decimals=6))
# Match common endpoints across adjoining ribbons
V=np.array([g.mesh(p)[0] for p in add])
nodes={}
for i,v in enumerate(V):
 for j,(x,y,h) in enumerate(v):
  nodes.setdefault((np.sign(x),round(y,5),round(h,5),j%2),[]).append((i,j))
for group in nodes.values():
 if len(group)>1:
  x=max((V[i,j,0] for i,j in group),key=abs)
  for i,j in group:V[i,j,0]=x
add=[g.make_vertex_hull(13968+i,v,col(add[i]),physics=False,decimals=6) for i,v in enumerate(V)]
from names import make,inspect_name
letters=make()
removed={p.get('instanceId') for p in P[11447:11475]}
assert removed==set(map(str,range(12165,12193)))
raw=Path('source.na').read_bytes()
def patch(m):
 key=m[1].decode()
 if key in removed:return b''
 return m[0] if key not in changes else m[0].replace(b'hex="'+changes[key][0].encode(),b'hex="'+changes[key][1].encode())
raw=re.sub(rb'<part [^>]*?instanceId="(\d+)".*?</part>',patch,raw,flags=re.S)
raw=raw.replace(b'<partGroups',b'\r\n    '.join(E.tostring(q) for q in add+letters)+b'\r\n    <partGroups')
Path('paint.na').write_bytes(raw)
inspect_name(E.parse('paint.na').find('ship'))
print(len(changes),len(add))
Path('changes.json').write_text(json.dumps(changes))



