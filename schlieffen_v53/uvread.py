import numpy as np,zipfile,io
from PIL import Image
t=np.load('../schlieffen_v45/uv.npz')
v,uv,k=[t[a] for a in ['v','uv','k']]
z=zipfile.ZipFile('../../施里芬.zip')
pic=np.array(Image.open(io.BytesIO(z.read('textures/gsb038_schlieffen_1944_deckhouse_a_pcep120_egerp16.jpg'))))[:,:,1]
def colors(x):
 b=(x%1*4096).astype(int)%4096;y=pic[b[:,1],b[:,0]]
 return ''.join(np.select([y<21,y<53,y>177],['B','D','W'],default='G'))
for zz in [12.304,-9.749]:
 c=v.mean(1);mask=(k==2)&(abs(c[:,2]-zz)<6.1)&(v[:,:,1].min(1)>9.99)&(v[:,:,1].min(1)<10.5)&(abs(c[:,0])<3.3)
 for a in [10.05,10.22,10.28,10.43,10.48]:
  m=mask&(abs(v[:,:,1].min(1)-a)<.01);idx=np.where(m)[0];idx=idx[np.argsort(c[idx,2])]
  if len(idx):print(zz,a,len(idx),colors(uv[idx].mean(1))[:110])
for zz in [12.304,-9.749]:
 c=v.mean(1);mask=(k==2)&(abs(c[:,2]-zz)<6.1)&(v[:,:,1].min(1)>10.2)&(v[:,:,1].min(1)<10.3)&(abs(c[:,0])<3.3)&(v[:,:,1].max(1)<10.5)&(v[:,:,1].max(1)>10.4)
 for sign in [-1,1]:
  idx=np.where(mask&(c[:,0]*sign>0))[0];idx=idx[np.argsort(c[idx,2])]
  print(zz,sign,[(round(float(c[i,2]),1),col) for i,col in zip(idx,colors(uv[idx].mean(1)))])
