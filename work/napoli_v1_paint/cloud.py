from base import *
d=np.load('uv.npz');v=d['v']*15;u=d['u'];m=d['m']
rng=np.random.default_rng(5);a,b,c=v.transpose(1,0,2);n=np.cross(b-a,c-a);w=np.linalg.norm(n,axis=1)
idx=np.repeat(np.arange(len(v)),np.ceil(w*35).astype(int));r=rng.dirichlet([1,1,1],len(idx))
p=np.einsum('ij,ijk->ik',r,v[idx]);q=np.einsum('ij,ijk->ik',r,u[idx]);rgb=np.zeros_like(p,dtype='uint8')
for i in [0,1]:
 im=np.asarray(Image.open(io.BytesIO(z.read(z.namelist()[1+i*4]))));j=m[idx]==i
 rgb[j]=im[((1-q[j,1])*len(im)).astype(int)%len(im),(q[j,0]*4096).astype(int)%4096]
np.savez('cloud',p=p,rgb=rgb,n=n[idx]/w[idx,None])
x,y,h=p.T
out=np.full((900,1960,3),150,np.uint8)
for i,s in enumerate([x,-x,y]):
 j=np.argsort(s);out[(290+i*300-(x[j] if i==2 else y[j]+8)*8-(140 if i==2 else 0)).astype(int).clip(0,899),((122-h[j])*8).astype(int)]=rgb[j]
Image.fromarray(out).resize((1470,675)).save('ref.jpg',quality=95)
for zz in range(-120,121,30):
 j=(abs(h-zz)<.2)&(abs(y-3)<.2)
 if j.any():print(zz,x[j].max())
