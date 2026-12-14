from seats import *
def inside(pos):
 pos=np.array(pos); ids=keys[((lo<pos-1e-5)&(hi>pos+1e-5)).all(1)]
 return [int(i) for i in ids if q[i].get('id') in ('701','0','789') and len(ng.ray_hits(pos,[.901,.21,.331],T[i]))%2]
if __name__=='__main__':
 for i,u in q.items():
  if u.get('id') in ('313','1252','1148') or kind.get(i) in ('wall','trunkGrille','boxGrille'):
   pos=xyz(u)
   if u.get('id')=='54':pos=pos-ng.rotation(u.find('rotation'))[:,1]*.05
   else:pos=pos+[0,.28,0]
   hits=inside(pos)
   if hits:print(i,kind.get(i,u.get('id')),hits)
 for x,y,z in [(3.99,22.388,29.25),(4.25,27.788,23.68),(3.02,8.039,5.71),(.51,5.5,-51.59),(9.83,5.5,-2.37),(9.84,5.5,1.73),(1.18,8.039,6.14),(8.27,5.5,33.94)]:
  print(x,inside([x,y+.28,z]))

