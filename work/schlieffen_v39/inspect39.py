from common39 import *
from shapely import Point
import survey,interfaces
def analyze(path):
 r=Revision(path);p=r.parts;m=survey_mesh(p)
 db=np.load(W/'open_stock.npz')
 flat=interfaces.mesh_faces(p,m)
 source=list(source_platforms(source_hull()))
 rows,masks=survey.examine(source,flat)
 seats=seatings(p,m,[i for i in m if m[i][1][1]>7.6])
 issues=[(s['id'],g['gap'],g['area']) for s in seats for g in s['lower_levels'][:1]]
 print('seats',len(issues),issues[:8])
 def surface(y,low=.045,high=.001):
  return unary_union([q for faces in flat.values() for h,q in faces if y-low<=h<=y+high])
 feet={}
 for i,x in p.items():
  k=x.get('id')
  if k not in db:continue
  v=db[k].reshape(-1,3)
  a=stock(x,v[v[:,1]<.0001])
  y=xyz(x)[1]
  q=surface(y,.001,.035)
  zs=np.unique(np.rint(v[v[:,1]<.0001,2]))
  h=stock(x,np.array([[0.,0.,z] for z in zs]))
  feet[i]=[round(Point(t[0],t[2]).distance(q),5) for t in h]
 print('feet',[(k,v) for k,v in feet.items() if max(v)>.025])
 for item in sorted(rows,key=lambda a:-a['missing_area'])[:24]:
  print(item['source_index'],item['y'],round(item['area'],2),round(item['missing_area'],2),np.round(item['missing'][0][1],2))
 walls={}
 for i,(t,l,h) in m.items():
  if l[1]<7.6 or h[1]-l[1]<.3 or p[i].get('id')!='701':continue
  q=cut(t,l[1]+.0005)
  if q.is_empty or q.area>2:continue
  support=surface(l[1],.001,.001)
  if support.is_empty or not q.intersects(support.buffer(.001)):
   walls[i]=[round(float(l[1]),4),round(q.distance(support),4) if not support.is_empty else None]
 print('walls',len(walls),list(walls.items())[:15])
 report(path.stem+'_inspection',dict(obj_regions=len(source),deviations=rows,seats=issues,post_axis_distances=feet,review_walls=walls))
if __name__=='__main__':analyze(W/'05_original.na')
