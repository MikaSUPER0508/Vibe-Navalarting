from common39 import *
def orient(quads):
 for j in (0,2,1,3):
  a,b,c,d=np.roll(np.arange(4),j)
  for lo,hi in [(0,1),(1,0)]:
   q=quads[[2*a+lo,2*b+lo,2*a+hi,2*b+hi,2*d+lo,2*c+lo,2*d+hi,2*c+hi]]
   if q[:4,2].mean()<=q[4:,2].mean():continue
   try:base.check_forward(0,*ng.mesh(ng.make_vertex_hull(0,q,decimals=8)))
   except (AssertionError,ValueError):continue
   return q
 raise ValueError(quads)
