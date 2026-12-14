from core40 import *
from contact import model,touch
raw=H/'04_wood.na'
if not raw.exists():raw.write_bytes(final.read_bytes())
r=Revision(raw);p=r.parts
fixed={}
for i,j in [(270161,12382),(270162,12382),(270163,42007),(270164,42007),(270171,30067),(270172,30067)]:
 v=verts(p[j]);z,x=np.unique(v[:,[2,0]]*[1,1],axis=0).T
 ends=sorted([(a,b) for a,b in zip(z,x) if b>0])
 (z0,x0),(z1,x1)=ends
 slope=(x1-x0)/(z1-z0)
 u=clone(p[i]);x,y,z=xyz(u);s=np.sign(x)
 z=min(max(z,z0+.322),z1-.322)
 n=np.array([s,-slope])/np.hypot(1,slope)
 X,Z=np.array([s*(x0+slope*(z-z0)),z])+.006*n
 setv(u,'position',[X,y,Z]);setv(u,'rotation',[0,np.degrees(np.arctan2(n[0],n[1]))%360,0])
 r.edits[i]=u;fixed[i]=j
# Share the boundary along the two tapered pads, removing rounding cracks from the OBJ export.
for i in (274334,274361):
 v=verts(p[i])
 for pt in v:
  if abs(abs(pt[0])-6.513)<.0001 or abs(abs(pt[0])-8.7465)<.0001:
   pt[2]=-14.895+(abs(pt[0])-5.9835)*1.263/3.291
 r.mesh(i,v)
for s in (-1,1):
 u=clone(p[64066])
 setv(u,'position',[s*1.112,17.257,37.431])
 setv(u,'rotation',[0,np.degrees(np.arctan2(s*.36,.173))%360,0])
 setv(u,'scale',[1,1.094/np.ptp(db['797'][:,:,1]),.952])
 r.add(u,memberships(r,64066))
 for end,z in [(4.766,16.2405),(4.798,-13.3155)]:
  for x,dz in [(end,-.465),(end,-.233),(end,.233),(end,.465),(end-1.06,-.465),(end-1.06,.465)]:
   circular(r,s*x,z+dz,17.283,18.149,.034,.034)
c=r.commit(final);m=model(c)
for i,j in fixed.items():assert touch(m[i][0],m[j][0],.00005),(i,j)
log('door_landing',fixed)
print('doors',fixed)
