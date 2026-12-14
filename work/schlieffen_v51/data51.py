import sys
sys.path.insert(0,'../schlieffen_v41')
from job import *
D=Path.cwd();base.HERE=D
r=Revision(D/'input.na');p=r.parts
o=Revision(D.parent/'schlieffen_v50/Schlieffen_V50.na').parts
V={i:verts(u) for i,u in p.items() if u.get('id')=='701' and u.get('ignorePhysics')!='true'}
if __name__=='__main__':
 print(len(p),len(o),Counter(color(u) for i,u in p.items() if i not in o or color(u)!=color(o[i])))
 for i,v in V.items():
  if v[:,2].max()>84 and v[:,2].min()<137 and v[:,1].min()>=-2.521 and v[:,1].max()<9.5 and v[:,0].min()<0<v[:,0].max() and v[:,1].min()<=1.3 and v[:,1].max()>=1.1:print(i,v.min(0),v.max(0),color(p[i]),p[i].find('armor').get('value'))
