from field import *
def raster(parts,res=13):
 W,H=300*res,53*res
 depth=np.full((2,H,W),-200.,np.float32);idx=np.zeros((2,H,W),np.int32)
 for i,u in parts.items():
  if u.get('id') not in ['701','0'] or u.get('customPartId') or xyz(u)[1]<-18:continue
  v,f=ng.mesh(u)
  if v[:,1].max()<-18:continue
  T=v[:,[2,1,0]]*[res,-res,1]+[150*res,40*res,0]
  tris=T[f];norm=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])[:,2]
  for j in np.where(abs(norm)>.003)[0]:
   tri=tris[j];x0,y0=np.maximum(0,tri[:,:2].min(0).astype(int));x1,y1=np.minimum([W,H],tri[:,:2].max(0).astype(int)+1)
   if x0>=x1 or y0>=y1:continue
   a,b=tri[1:]-tri[0];det=norm[j]
   X=np.arange(x0,x1)+.5-tri[0,0];Y=np.arange(y0,y1)[:,None]+.5-tri[0,1]
   A=(X*b[1]-Y*b[0])/det;B=(Y*a[0]-X*a[1])/det
   sign=1 if det>0 else -1;side=int(sign==1)
   z=(tri[0,2]+A*a[2]+B*b[2])*sign;d=depth[side,y0:y1,x0:x1]
   ok=(A>=-1e-6)&(B>=-1e-6)&(A+B<=1.000001)&(z>d)
   d[ok]=z[ok];idx[side,y0:y1,x0:x1][ok]=i*256+j//2+1
 return idx
def view(parts,idx,name):
 a=np.vstack(idx);im=np.full((*a.shape,3),[201,215,220],np.uint8)
 ids,inv=np.unique(a//256,return_inverse=True)
 cols=np.array([list(bytes.fromhex(color(parts[i]))) if i in parts else [201,215,220] for i in ids],np.uint8)
 im=cols[inv.reshape(a.shape)];im[a==0]=[201,215,220]
 im=Image.fromarray(im);im.resize((3000,800),Image.Resampling.LANCZOS).save(name+'.png')
 im.resize((1440,384),Image.Resampling.LANCZOS).save(name+'_s.png')
if __name__=='__main__':
 idx=raster(p);np.save('visibility.npy',idx);view(p,idx,'base')
 print(idx[:,int(36*13),150*13]//256)

