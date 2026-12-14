import sys,json
from pathlib import Path
H=Path(__file__).resolve().parent
sys.path.insert(0,str(H.parent/'schlieffen_v39'))
from common39 import *
from forms import orient
from shapely import Point, LineString, MultiPoint
from shapely.ops import nearest_points
from collections import Counter
base.HERE=H
v39=SAVES/out.name
snapshot=H/'input.na'
if not snapshot.exists():
 assert out.read_bytes()==v39.read_bytes()
 snapshot.write_bytes(v39.read_bytes())
a1=H/'01_platforms.na';a2=H/'02_baffles.na';a3=H/'03_contour.na';final=H/'Schlieffen_V40.na'
db={}
for f in (W.parent/'schlieffen_v36/upper_stock.npz',W/'stock.npz',W/'open_stock.npz',W/'other_stock.npz'):
 db.update(dict(np.load(f)))
def log(name,v):(H/(name+'.json')).write_text(json.dumps(v,ensure_ascii=False,indent=1),encoding='utf8')
def part(r,v,ref=270098,paint=None):
 u=make_child(r.parts[ref],r.next_id,np.asarray(v),paint or color(r.parts[ref]))
 return r.add(u,memberships(r,ref))
def prism(r,pts,lo,hi,ref=270098,paint=None):
 return part(r,orient(np.array([[x,y,z] for x,z in pts for y in [lo,hi]])),ref,paint)
def cover(m,y):
 return section(m,[j for j,(t,l,h) in m.items() if l[1]<y<h[1]],y).buffer(.00012)
def setv(x,tag,v):
 x.find(tag).attrib.update({k:str(round(float(a),9)) for k,a in zip('xyz',v)})
def circular(r,x,z,y0,y1,d0,d1):
 u=clone(r.parts[12392]);u.find('data').attrib.update(height=str(d1),length=str(round(y1-y0,6)),frontWidth=str(d0),backWidth=str(d1),heightScale=str(round(d0/d1,8)))
 setv(u,'position',[x,(y0+y1)/2,z]);return r.add(u)
def rail(r,a,b,y,h=.875):
 a,b=np.array(a),np.array(b);d=b-a;L=np.linalg.norm(d)
 u=clone(r.parts[30054]);k=1299 if L<2.28 else (1300 if L<4.65 else 1301)
 u.set('id',str(k));x,z=(a+b)/2
 setv(u,'position',[x,y,z]);setv(u,'rotation',[0,np.degrees(np.arctan2(d[0],d[1]))%360,0])
 setv(u,'scale',[.82,h/1.0435,L/{1299:2,1300:4,1301:10}[k]])
 return r.add(u)
def posts(x):
 v=db[x.get('id')].reshape(-1,3);z=np.unique(np.rint(v[v[:,1]<.0001,2]))
 return stock(x,np.array([[0.,0.,t] for t in z]))
def supports(c):
 m=survey_mesh(c);levels={};bad=[];n=0
 for i,x in c.items():
  if x.get('id') not in ['1299','1300','1301']:continue
  y=xyz(x)[1]
  if y not in levels:levels[y]=cover(m,y-.00035)
  for X,_,Z in posts(x):
   n+=1;pt=Point(X,Z);q=levels[y]
   if q.is_empty or q.distance(pt)>.00085:
    bad.append((i,round(X,4),round(Z,4),round(y,4),round(q.distance(pt),5),np.round(nearest_points(pt,q)[1].coords[0],5).tolist() if not q.is_empty else []))
 print('posts',n,'unsupported',len(bad))
 for row in bad[:15]:print(*row)
 return n,bad
