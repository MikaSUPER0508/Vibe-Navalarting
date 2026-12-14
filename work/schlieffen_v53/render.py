from newcheck import *
from PIL import Image,ImageDraw,ImageFont
def tris(parts):
 for i,t in T.items():
  l,h=B[i]
  if (h<ctr-rangev).any() or (l>ctr+rangev).any():continue
  yield t,np.array(list(bytes.fromhex(q[i].find('color').get('hex')[:6])),float)
def unit(x):return x/np.linalg.norm(x)
def render(pp,az,alt):
 w=1040;h=650
 buf=np.full((h,w),-1e6);im=np.full((h,w,3),[227,232,235],np.uint8)
 a,b=np.radians([az,alt]);eye=np.array([np.cos(b)*np.sin(a),np.sin(b),np.cos(b)*np.cos(a)])
 right=unit(np.cross([0,1,0],eye));up=np.cross(eye,right)
 mat=np.array([right,-up,eye]).T
 for t,col in tris(pp):
  pos=(t-ctr)@mat*zoom+[w/2,h/2,0]
  norm=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
  norm/=np.maximum(1e-12,np.linalg.norm(norm,axis=1)[:,None])
  norm*=np.sign(norm@eye)[:,None]
  lum=.48+.30*np.maximum(0,norm@eye)+.68*np.maximum(0,norm@unit(eye+right*.82+up*1.6))
  for tri,l in zip(pos,lum):
   x0,y0=np.maximum(0,tri[:,:2].min(0).astype(int));x1,y1=np.minimum([w,h],tri[:,:2].max(0).astype(int)+1)
   if x0>=x1 or y0>=y1:continue
   u,v=tri[1:]-tri[0];det=u[0]*v[1]-v[0]*u[1]
   if abs(det)<.001:continue
   X=np.arange(x0,x1)-tri[0,0];Y=np.arange(y0,y1)[:,None]-tri[0,1]
   A=(X*v[1]-Y*v[0])/det;B=(Y*u[0]-X*u[1])/det
   z=tri[0,2]+A*u[2]+B*v[2];s=buf[y0:y1,x0:x1]
   ok=(A>=0)&(B>=0)&(A+B<=1)&(z>s)
   s[ok]=z[ok];im[y0:y1,x0:x1][ok]=np.clip(col*l,0,255).astype(np.uint8)
 return Image.fromarray(im)



out=Image.new('RGB',(2080,1950),'white')
for n,(xyz0,az,alt,zoom,span) in enumerate([([15.6,5.8,33.8],108,35,117,[4,3,5]),([8.3,7,-44.6],122,21,81,[3.4,3,6.5]),([2,11.46,12.3],108,13,70,[3.4,4.15,6.5]),([2,11.46,-9.75],107,12,74,[3.4,4.1,6.2]),([2.6,23.37,12.32],100,52,138,[1.5,2.1,4.1]),([8,7,-44.6],95,20,78,[2.75,3,6.4])]):
 ctr=np.array(xyz0);rangev=np.array(span)
 pic=render(q,az,alt);out.paste(pic,(n%2*1040,n//2*650))
ctr=np.array([4.3,10,18.55]);rangev=np.array([4,3,5]);zoom=107
out.paste(render(q,49,13),(1040,1300))
out.save('V54.png');out.resize((920,862),Image.Resampling.LANCZOS).save('small.png')
