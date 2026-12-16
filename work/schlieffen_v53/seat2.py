from inside import *
from build import stockpart,added,tags as addtags,setv
def fits(x,y,z,k,sc):
 if inside([x,y+.26,z]):return False
 u=stockpart(k,[x,y,z],[0,0,0],sc,'6B777B','small')
 i=max(added);added.pop(i);addtags['small'].pop()
 m=mesh(u);l,h=bounds(m)
 bot=m.reshape(-1,3);bot=bot[bot[:,1]<l[1]+.001]
 for pos in bot[::max(1,len(bot)//8)]:
  hit=floors(pos[0],y,pos[2],.09)
  if not hit or abs(hit[0][0]-y)>.003:return False
 for j in keys[((lo<h+.025)&(hi>l+.025)).all(1)]:
  if touch(m,T[j],.016):return False
 return True
plans=[(2.67,22.388,30.21,313),(1.04,22.378,31.8,313),(3.99,22.388,29.25,1252),(4.49,27.788,23.68,1252),(3.02,8.039,5.71,1252),(.63,5.5,-51.71,1074),(9.83,5.5,-2.37,1074),(9.84,5.5,1.73,1074),(1.18,8.039,6.38,1074),(8.03,5.5,34.06,1074),(.7,7.85,64.1,1074)]
if __name__=='__main__':
 for a,y,b,k in [(7.65,8.039,15.06,1252),(3.02,8.039,5.71,1252),(2.67,22.388,30.21,313),(1.04,22.388,31.8,313),(.7,7.84295,64.1,1074)]:
  sc={313:[.34,.66,.34],1252:[.54,1.13,.54] if y>20 else [.88,.64,.88],1074:[.69,.51,.69]}[k]
  for dx,dz in sorted([(i*.14,j*.14) for i in range(-9,10) for j in range(-9,10) if i*i+j*j<=81],key=lambda r:np.linalg.norm(r)):
   if all(fits(s*(a+dx),y,b+dz,k,sc) for s in [-1,1]):
    print(k,a,b,'->',round(a+dx,3),round(b+dz,3));break
  else:print('skip',a,b)

