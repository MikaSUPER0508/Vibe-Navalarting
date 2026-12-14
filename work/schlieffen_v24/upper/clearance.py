from inspect_upper import *
from shapely.geometry import box,Point,LineString
from shapely.ops import unary_union
def check(filename):
 ps=pmap(E.parse(filename).find('ship')); data=json.loads((D/'report.json').read_text('utf8')); result={};ms={}
 for i,p in ps.items():
  if p.get('id') not in ('701','0'):continue
  x,y,z=pos(p)
  if 15<z<56 and 6<y<22 and abs(x)<18:ms[i]=ng.mesh(p)
 for stair in data['stairs']:
  i=stair['instance'];p=ps[i];x,yl,entry=pos(p);sgn=1 if p.find('rotation').get('y')=='180' else -1;size=np.array([float(p.find('scale').get(k)) for k in 'xyz']);
  if p.get('id')=='1245':yl-=.0751763*size[1];entry-=sgn*.225*size[2]
  seen={};floors={}
  for f in np.linspace(.02,.98,19):
   y=yl+stair['rise']*f; z=entry+stair['run']*sgn*f
   for h in (.10,.45,.9,1.45):
    yy=y+h;region=box(x-.25,z-.03,x+.25,z+.03)
    for j,(v,faces) in ms.items():
     mins,maxs=v.min(0),v.max(0)
     if not(mins[1]<yy<maxs[1] and mins[2]-.03<z<maxs[2]+.03 and mins[0]-.25<x<maxs[0]+.25):continue
     tri=v[faces];a=tri.reshape(-1,3);b=np.roll(tri,-1,axis=1).reshape(-1,3);keep=(a[:,1]<=yy)!=(b[:,1]<=yy);a,b=a[keep],b[keep]
     if len(a):
      cut=a+(b-a)*((yy-a[:,1])/(b[:,1]-a[:,1]))[:,None];q=MultiPoint(cut[:,[0,2]]).convex_hull
      if q.intersection(region).area>.0005:seen[j]=max(seen.get(j,0),round(q.intersection(region).area,5))
  for frac,name in [(0,'foot'),(1,'head')]:
   y=yl+stair['rise']*frac;z=entry+stair['run']*sgn*frac;xp=x;zp=z+(1 if frac==1 else -1)*sgn*.14;point=Point(xp,zp);matches=[]
   for j,(v,f) in ms.items():
    hi=v[:,1].max();upper=v[abs(v[:,1]-hi)<.0001][:,[0,2]];shape=MultiPoint(upper).convex_hull
    if abs(y-hi)<.065 and shape.distance(point)<.045:matches.append((j,round(float(hi-y),4),round(shape.distance(point),4)))
   floors[name]=matches
  result[i]={'clearance':seen,'landings':floors}
 return result
if __name__=='__main__':print(json.dumps(check(D/'upper.na'),indent=1))
