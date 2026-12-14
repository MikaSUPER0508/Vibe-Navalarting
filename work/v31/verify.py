from build import *
import hashlib
# Check surface mismatch at subdivided common boundary (including transitions from full-height solids).
for a in range(1,R.shape[1]-1):
 assert np.all(np.diff(ys)>0)
boundary=[]
for y,source_y,k in [(4.05,4.051,0),(8.511,8.511,2),(9.3194,9.3194,3)]:
 ring=np.c_[R[k,:,0],R[k,:,1]]
 poly=Polygon(np.r_[ring,ring[::-1]*[-1,1]])
 boundary.append(poly.boundary.hausdorff_distance(section(source_y).boundary))
# All input sill parts are preserved with native XML coordinates.
for i,e in p.items():assert E.tostring(e)==E.tostring(rs.find(f"part[@instanceId='{i}']"))
for y,wall in [(16.55,2.739),(19.15,3.345),(21.65,4.1085)]:
 for yy in np.linspace(y-.15,y+.15,5):
  for z in np.linspace(-1.65,.37,11):
   a=[x for x,i in hits(tris,yy,z)];assert min(abs(x-wall) for x in a)<.0001 and min(abs(x+wall) for x in a)<.0001
print('outline errors (m)',boundary,'sill rays',165)
