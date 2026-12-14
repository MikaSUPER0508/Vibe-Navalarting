from inspect_upper import *
sys.path.append(str(ROOT/'work/schlieffen_v17_upper'))
from extract_stock import GAME,walk,UnityPy
if not (D/'stock.npz').exists():
 env=UnityPy.load(str(GAME/'globalgamemanagers'),str(GAME/'resources.assets'))
 res=dict(next(obj.read().m_Container for obj in env.objects if obj.type.name=='ResourceManager'))
 meshes={str(i):np.concatenate(list(walk(res[f'parts/{i}'].read(),np.eye(3),np.zeros(3),True))) for i in (318,1245,969,970,971,972,973)}
 np.savez_compressed(D/'stock.npz',**meshes)
for k,mesh in np.load(D/'stock.npz').items():
 print('stock',k,mesh.min((0,1)),mesh.max((0,1)))
 if k in ('318','1245'):
  t=mesh[np.ptp(mesh[:,:,1],axis=1)<.002]; t=t[abs(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])[:,1])>.001]
  for v in np.unique(t[:,:,1].mean(1).round(2)):
   p=t[abs(t[:,:,1].mean(1)-v)<.0051].reshape(-1,3)
   if len(p)>0:print(v, p.min(0).round(3),p.max(0).round(3))
src=np.load(ROOT/'work/schlieffen_v17_upper/reference.npz')
sys.path.insert(0,str(ROOT/'work/schlieffen_v4'))
from sections import components
treads=collections.defaultdict(list)
for k in src:
 if 'midfront' not in k:continue
 for m in components(src[k]):
  v=m.reshape(-1,3);a,b=v.min(0),v.max(0);x,y,z=b-a;c=(b+a)/2
  if 7<c[1]<32 and 18<c[2]<55 and .01<y<.14 and (.045<min(x,z)<.27 and .35<max(x,z)<.91):
   treads[(k,round(c[0],2) if x>z else round(c[2],2),'X' if x>z else 'Z')].append(c.round(3).tolist())
for key,cs in treads.items():
 if len(cs)>2 and np.ptp(np.array(cs)[:,1])>.4:print('flight',key,sorted(cs,key=lambda c:c[1]))
