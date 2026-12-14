import sys
sys.path.insert(0,'../schlieffen_v41')
from job import *
K=Path(__file__).resolve().parent
base.HERE=K
r=Revision(K/'latest.na');p=r.parts
old=Revision(K.parent/'schlieffen_v43/Schlieffen_V43.na').parts
src=list(source_hull().values())
if __name__=='__main__':
 for i,u in old.items():
  if i not in p or color(u)!=color(p[i]):print(i,color(u),xyz(u))
 for i,u in p.items():
  x,y,z=xyz(u)
  if -90<z<-48 and abs(x)<6 and y>5.5 and u.get('id') in ['701','0']:print(i,color(u),x,y,z)

