from model import *
from collections import defaultdict
from contact import touch
tags=defaultdict(list);rails=[];joins=[];land=[];ladders=[]
def add(k,pos,scale,rot=0,col='667278',tag='detail',phys=True):
 u=clone(p[62084]);u.set('id',str(k));setv(u,'position',pos);setv(u,'rotation',[0,rot%360,0] if np.isscalar(rot) else rot);setv(u,'scale',scale)
 u.find('color').set('hex',col)
 if not phys:u.set('ignorePhysics','true')
 i=r.add(u);tags[tag].append(i);return i
def plate(v,tag='landing',col='59666B'):
 u=make_child(p[1266],r.next_id,orient(np.array(v)),col)
 i=r.add(u);tags[tag].append(i);return i
def pad(x,z,w,l,y,Y,tag='landing',col='59666B'):
 return plate([[x+a*w/2,b,z+c*l/2] for a,c in [(-1,-1),(-1,1),(1,1),(1,-1)] for b in (y,Y)],tag,col)
def span(a,b,h=.87):
 a=np.array(a);b=np.array(b);d=b-a;L=np.linalg.norm(d)
 k=1299 if L<=2.4 else 1300 if L<5.1 else 1301
 i=add(k,(a+b)/2,[.8,h/1.0435,L/{1299:2,1300:4,1301:10}[k]],[-np.degrees(np.arcsin(d[1]/L))%360,np.degrees(np.arctan2(d[0],d[2]))%360,0],'707D83','guards',False)
 rails.append(i);joins.append((i,a,b));return i
def ends(i):return sorted(posts(p[i])[[0,-1]],key=lambda a:a[2])
def cutrail(i,z,half):
 a,b=ends(i);r.removed.add(i)
 for l,h in [(a[2],z-half),(z+half,b[2])]:
  if h-l>.05:
   at=lambda Z:a+(b-a)*(Z-a[2])/(b[2]-a[2])
   span(at(l),at(h),xyz(p[i],'scale')[1]*1.0435)
def ladder(x,z,y,Y,angle,s,wall=.15):
 a=np.radians(angle);dx,dz=s*np.sin(a),np.cos(a)
 i=add(794 if Y-y<4 else 797,[x*s+dx*wall,y,z+dz*wall],[1,(Y-y)/(3.015 if Y-y<4 else 5.015),1],s*angle,'59666B','ladders')
 ladders.append(i)
 for t in [.15,Y-y-.15]:
  for side in [-1,1]:
   xx=s*x+side*.183*dz;zz=z-side*.183*dx
   q=[(xx+dx*u+dz*v,zz+dz*u-dx*v) for u,v in [(-.012,-.023),(-.012,.023),(wall,.023),(wall,-.023)]]
   plate([[X,Y0,Z] for X,Z in q for Y0 in [y+t-.024,y+t+.024]],'ladder_feet','59666B')
for s in [-1,1]:
 for fore in [True,False]:
  x,z=(9.61,43.23) if fore else (6.58,-37.89)
  baseY=5.536;top=8.03891 if fore else 8.039
  low=pad(s*x,z-1.86,.995,.96,5.5,baseY)
  i=add(318,[s*x,baseY,z-1.55],[1.01,(top-baseY)/3,.775],180,'63747A','stairs')
  X=10.155 if fore else 7.145
  z1=43.66 if fore else -37.2
  xx=9.13029 if fore else 6.5617
  rate=.13029/3.515 if fore else 2.7667/3.055
  slope=5.20389/3.67 if fore else 3.2143/4.07
  z2=z1+(X-xx)/slope
  Y=lambda t:8.0389+(t-43.66)*(-.18666/3.67 if t>=43.66 else -.0001/3.515) if fore else 8.039
  def slab(q):
   return plate([[a*s,Y(b)+h,b] for a,b in q for h in [-.11,0]])
  j=slab([(xx+rate*(z-z1),z),(X,z),(X,z1),(xx,z1)])
  k=slab([(xx,z1),(X,z1),(X,z2-.00016),(X-.000226 if fore else X-.000126,z2-.00016)])
  land.append([i,low,j,k])
  if fore:
   u,v=(11885,11886) if s<0 else (11907,11908)
   a=ends(u)[0];b=ends(v)[1];r.removed.update([u,v])
   A=[s*9.075,Y(z)-.01,z+.03];B=[s*(X-.045),Y(z2)-.01,z2]
   span(a,A,1.0435);span(B,b,1.0435)
  else:
   u=11867 if s<0 else 11889
   a,b=ends(u);r.removed.add(u)
   A=[s*5.892,8.029,z+.04];B=[s*(X-.045),8.029,z2]
   mid=a+(b-a)*(-39.94-a[2])/(b[2]-a[2])
   span(mid,A,1.0435);span(B,b,1.0435)
  C=[s*(X-.045),top,z+.04]
  span(C,[s*(X-.045),Y(z1),z1],1.0435)
  span([s*(X-.045),Y(z1),z1],B,1.0435)
  # short returns from rail to stair cheeks
  span(A,[s*(x-.362),top,z+.04],1.0435)
  span([s*(x+.362),top,z+.04],C,1.0435)
 for z,X,u in [(27.16,9.016,11882 if s<0 else 11904),(-26.83,9.002,11870 if s<0 else 11892),(43.18,7.4925,274391 if s<0 else 274400)]:
  cutrail(u,z,.41)
  ladder(X,z,8.039 if z>40 else 5.5,10.378 if z>40 else 8.039,90,s)
 # gallery return on the tapered face
 z=50.625;X=7.4925-(z-46.9995)*3.8745/5.52
 ladder(X,z,7.84,10.378,90-np.degrees(np.arctan(3.8745/5.52)),s)
 r.removed.add(274399 if s<0 else 274408)
for i in [62076,62084,62077,62085,62079,62087,260001,260003]:
 u=r.edits[i]=clone(p[i]);x,y,z=xyz(u)
 low=cast(x,z,y+.15)[0][0]
 top={62076:10.391,62084:10.391,62077:12.788,62085:12.788,62079:18.334,62087:18.334,260001:10.381,260003:10.381}[i]
 v=xyz(u,'scale');v[1]=(top-low)/3
 setv(u,'scale',v);setv(u,'position',[x,low,z])
def stage(name):
 print({k:len(v) for k,v in tags.items()},len(r.additions),len(r.removed))
 c=r.commit(K/(name+'.na'));print(staircheck(c))
 return c
if __name__=='__main__':
 c=stage('stairs');m2=survey_mesh(c)
 for i in tags['stairs']:
  a,l,h=m2[i];print('stair',i,[j for j,(t,b,e) in m2.items() if j!=i and np.all(l<e)&np.all(b<h) and touch(t,a,.00001)])
 print(supports(c)[1][:4])

