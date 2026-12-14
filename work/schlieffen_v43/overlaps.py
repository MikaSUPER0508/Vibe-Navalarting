from info import *
import shapely as sh
def overlap(c,changed):
 a={}
 for i,u in c.items():
  if u.get('id')!='701':continue
  v=verts(u);y=max(v[:,1])
  if y<5.49:continue
  q=MultiPoint(v[abs(v[:,1]-y)<.00001][:,[0,2]]).convex_hull
  if q.area:a.setdefault(round(y,5),{})[i]=q
 bad=[]
 for y,d in a.items():
  t=sh.STRtree(list(d.values()));ids=list(d)
  for i,q in d.items():
   if i not in changed:continue
   for n in t.query(q):
    j=ids[n]
    if j==i or (j in changed and j<i):continue
    area=d[j].intersection(q).area
    if area>.00001:bad.append((i,j,y,round(area,6)))
 return bad
if __name__=='__main__':
 c=Revision(K/'Schlieffen_V43.na').parts
 j=json.load(open('Schlieffen_V43_check.json'))
 print(overlap(c,set(j['changed']+j['added']))[:45])
 for i in [5211,7081,7727,7729,0,1,274880,274882,275280]:
  v=verts(c[i]);print(i,color(c[i]),v.min(0),v.max(0))
