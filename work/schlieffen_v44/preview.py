from info import *
from PIL import Image,ImageDraw,ImageFont
f=K/'Schlieffen_V44.na'
c=Revision(f).parts
j=json.load(open('Schlieffen_V44_check.json'))
ids=set(range(260005,260062))|set(j['added'])
def tris(parts):
 for i in ids&parts.keys():
  u=parts[i];k=u.get('id')
  if k in ('0','701'):
   a,b=ng.mesh(u);t=a[b]
  else:t=stock(u,db[k])
  yield t,np.array(list(bytes.fromhex(color(u))),float)
def unit(x):return x/np.linalg.norm(x)
def render(pp,az,alt):
 w=1500;h=820
 buf=np.full((h,w),-1e6);im=np.full((h,w,3),[227,232,235],np.uint8)
 a,b=np.radians([az,alt]);eye=np.array([np.cos(b)*np.sin(a),np.sin(b),np.cos(b)*np.cos(a)])
 right=unit(np.cross([0,1,0],eye));up=np.cross(eye,right)
 mat=np.array([right,-up,eye]).T
 for t,col in tris(pp):
  pos=(t-[0,7.53,-65.1])@mat*85+[w/2,h/2,0]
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
if __name__=='__main__':
 out=Image.new('RGB',(3000,1640),'white')
 for k,pp in enumerate([p,c]):
  for n,(a,b) in enumerate([(56,17),(-132,20)]):
   pic=render(pp,a,b);g=ImageDraw.Draw(pic);g.text((50,34),'V43' if not k else 'V44',fill='#223243',font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',42))
   out.paste(pic,(1500*k,820*n))
 out.resize((2100,1148),Image.Resampling.LANCZOS).save('comparison.png')
 out.resize((1050,574),Image.Resampling.LANCZOS).save('small.png')
