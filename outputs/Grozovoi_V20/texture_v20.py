from pathlib import Path
import numpy as np
from PIL import Image
from collections import defaultdict, Counter
from survey_v20 import A,D

def load_source():
 ps=[]; vt=[]; sel={};obj='';material='';f=defaultdict(list)
 for ln in A.OBJ.open(encoding="utf-8-sig"):
  a=ln.split()
  if not a:continue
  k=a[0]
  if k=='v':ps.append(list(map(float,a[1:4])))
  elif k=='vt':vt.append(list(map(float,a[1:3])))
  elif k=='o':obj=a[1]
  elif k=='usemtl':material=a[1]
  elif k=='f' and obj.startswith('rsd021_grozovoy_1945'):
   ind=[j.split('/') for j in a[1:]]
   ind=[[int(j[0])-1,int(j[1])-1] for j in ind]
   f[material].extend([ind[0],ind[i],ind[i+1]] for i in range(1,len(ind)-1))
 return np.asarray(ps)*15,np.array(vt),{k:np.array(v) for k,v in f.items()}

def hit_points(t,uv,pts):
 o=t[:,0,1:]
 a=t[:,1,1:]-o
 b=t[:,2,1:]-o
 d=a[:,0]*b[:,1]-a[:,1]*b[:,0]
 keep=np.abs(d)>1e-8
 t,uv,o,a,b,d=(v[keep] for v in (t,uv,o,a,b,d))
 x=pts[:,0,None]-o[:,0]
 y=pts[:,1,None]-o[:,1]
 u=(x*b[:,1]-y*b[:,0])/d
 v=(a[:,0]*y-a[:,1]*x)/d
 val=t[None,:,0,0]+u*(t[:,1,0]-t[:,0,0])+v*(t[:,2,0]-t[:,0,0])
 val=np.where((u>=-1e-7)&(v>=-1e-7)&(u+v<=1+1e-7),val,-np.inf)
 i=val.argmax(axis=1);j=np.arange(len(i))
 q=(uv[i,0]+u[j,i,None]*(uv[i,1]-uv[i,0])+v[j,i,None]*(uv[i,2]-uv[i,0]))
 return q,val[j,i]

def texture():
 v,uv,fs=load_source()
 # Use the verified main-hull triangles and original UVs, indexed by world coordinates.
 faces={}
 for m,f in fs.items():
  print('material',m,len(f))
  for t in f:
   key=tuple(sorted(map(tuple,v[t[:,0]].round(5))))
   faces[key]=(t,m)
 t=[];u=[];names=Counter()
 for z in A.T:
  key=tuple(sorted(map(tuple,z.round(5))))
  if key in faces:
   f,m=faces[key]
   t.append(v[f[:,0]])
   u.append(uv[f[:,1]])
   names[m]+=1
 print('matched',len(t),len(A.T),names)
 t,u=np.array(t),np.array(u)
 im=np.array(Image.open(A.OBJ.parent/'textures'/'rsd021_grozovoy_1945_a_pcep120_erusp44.jpg').convert("RGB"))
 print('texture',im.shape)
 ys=np.arange(-4.8,4.61,.025)
 zs=np.arange(-60,62,4)
 a,b=np.meshgrid(ys,zs)
 q=np.c_[a.ravel(),b.ravel()]
 rgb=np.zeros((len(q),3),np.uint8);width=np.zeros(len(q))
 for i in range(0,len(q),180):
  p=q[i:i+180];h,xx=hit_points(t,u,p)
  n=np.rint(np.mod(h*[1,-1],1)*[im.shape[1]-1,im.shape[0]-1]).astype(int)
  n=np.clip(n,[0,0],[im.shape[1]-1,im.shape[0]-1])
  rgb[i:i+len(p)]=im[n[:,1],n[:,0]]
  width[i:i+len(p)]=xx
 rgb=rgb.reshape(len(zs),len(ys),3)
 width=width.reshape(len(zs),len(ys))
 for iy,y in enumerate(ys):
  if abs(y*10-round(y*10))<.00001 and -.95<y<1.21:
   r=rgb[(width[:,iy]>3)&(abs(zs)<=48),iy]
   print(round(y,3),np.median(r,axis=0).astype(int),np.percentile(r,[15,85],axis=0).astype(int))
 np.savez(D/'uv_samples.npz',rgb=rgb,ys=ys,zs=zs,width=width)
 view=np.flipud(rgb.transpose(1,0,2))
 view[np.flipud(width.T)<1]=[5,5,5]
 Image.fromarray(view).resize((780,470),Image.Resampling.NEAREST).save(D/'waterline_uv.png')
if __name__=='__main__':texture()


