from info import *
import shapely as sh
db.update(dict(np.load('stock.npz')))
m=survey_mesh(p)
def cutat(z,x,X,y):
 b=box(x,z-3,X,z+3)
 a=cover(m,y).intersection(b).simplify(.002)
 print(y,sh.to_wkt(a,rounding_precision=3)[:370])
if __name__=='__main__':
 for z,x,X in [(43,8,11),(-38,5,8)]:
  for y in [5.499,5.51,7.9,7.975,8.02,8.045]:cutat(z,x,X,y)
  for i,u in p.items():
   a,b,d=xyz(u)
   if abs(d-z)<6 and 5<=b<=8.1 and a>x-1 and u.get('id') in ['1299','1300','1301','1294','1295','1293']:print(i,posts(u)[[0,-1]].round(3))
 for j in [6,10]:
  a=list(source_hull().values())[j];v=np.unique(a.reshape(-1,3).round(5),axis=0);v=v[(v[:,0]>6.1)&(v[:,0]<6.18)&(v[:,2]<-37)&(v[:,2]>-39)] if j==6 else v[(v[:,0]>9.13)&(v[:,0]<9.2)&(v[:,2]>42)&(v[:,2]<44)]
  print(v[:12])
 print(np.unique(db['318'].reshape(-1,3).round(3),axis=0)[::32])
