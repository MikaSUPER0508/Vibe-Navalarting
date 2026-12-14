from info import *
from PIL import Image
obj=source_hull.__globals__['OBJ']
pal=np.array([[194,204,211],[16,21,26],[40,49,55],[101,117,123],[249,249,244]],np.uint8)
def load():
 if not Path('uv.npz').exists():
  d={};v=[];uv=[];f=[];k=[];active=False
  for line in obj.with_suffix('.mtl').read_text().splitlines():
   if line.startswith('newmtl '):mat=line.split()[1]
   if line.startswith('map_Kd textures/gsb038') and '_a_pcep' in line:d[mat]=1+int('deckhouse' in line)
  for line in obj.open(encoding='utf-8-sig'):
   if line.startswith('v '):v.append(line.split()[1:4])
   if line.startswith('vt '):uv.append(line.split()[1:3])
   if line.startswith('o '):active=line.split()[1].startswith('gsb038_schlieffen_1944')
   if line.startswith('usemtl '):mat=line.split()[1]
   if active and line.startswith('f ') and mat in d:
    a=[list(map(int,w.split('/')[:2])) for w in line.split()[1:]]
    for i in range(1,len(a)-1):f.append([a[0],a[i],a[i+1]]);k.append(d[mat])
  a=np.array(f)-1
  np.savez_compressed('uv.npz',v=np.array(v,float)[a[:,:,0]]*15,uv=np.array(uv,float)[a[:,:,1]]*[1,-1]+[0,1],k=k)
 t=np.load('uv.npz')
 pics=[None]
 for s in ['','_deckhouse']:
  im=np.array(Image.open(obj.parent/('textures/gsb038_schlieffen_1944'+s+'_a_pcep120_egerp16.jpg')))
  a=im[:,:,1];print(s,Counter(a[::8,::8].flatten().tolist()).most_common(12))
  pics.append(np.select([a<21,a<53,a>177],[1,2,4],default=3).astype('uint8'))
 return t['v'],t['uv'],t['k'],pics
R=18
def project(v,uv,k,pics,s):
 H,W=36*R,300*R
 buf=np.full((H,W),-1000.,np.float32);im=np.zeros((H,W),np.uint8)
 for t,u,h in zip(v,uv,k):
  if t[:,1].max()<.5:continue
  tri=t[:,[2,1,0]]*[R,-R,s]+[150*R,36*R,0];x0,y0=np.maximum(0,tri[:,:2].min(0).astype(int));x1,y1=np.minimum([W,H],tri[:,:2].max(0).astype(int)+1)
  if x0>=x1 or y0>=y1:continue
  a,b=tri[1:]-tri[0];det=a[0]*b[1]-b[0]*a[1]
  if abs(det)<.001:continue
  X=np.arange(x0,x1)-tri[0,0];Y=np.arange(y0,y1)[:,None]-tri[0,1]
  A=(X*b[1]-Y*b[0])/det;B=(Y*a[0]-X*a[1])/det
  z=tri[0,2]+A*a[2]+B*b[2];d=buf[y0:y1,x0:x1]
  ok=(A>=-1e-6)&(B>=-1e-6)&(A+B<=1.000001)&(z>d)
  if not ok.any():continue
  d[ok]=z[ok]
  U=((u[0]+A[ok,None]*(u[1]-u[0])+B[ok,None]*(u[2]-u[0]))*4096).astype(int)%4096
  im[y0:y1,x0:x1][ok]=pics[h][U[:,1],U[:,0]]
 return im
if __name__=='__main__':
 a=load();ims=np.array([project(*a,s) for s in [-1,1]])
 np.save('ref.npy',ims);Image.fromarray(pal[np.vstack(ims)]).resize((1440,346)).save('ref.png')
