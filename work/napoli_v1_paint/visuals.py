import UnityPy,numpy as np
from pathlib import Path
from UnityPy.helpers.MeshHelper import MeshHandler
root=Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
def walk(go,mat=None):
 comps={j.component.deref().type.name:j.component for j in go.m_Component}
 t=comps['Transform'].read()
 x,y,z,w=[getattr(t.m_LocalRotation,k) for k in 'xyzw']
 a=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
 m=np.eye(4);m[:3,:3]=(np.eye(3)+2*w*a+2*a@a)@np.diag([getattr(t.m_LocalScale,k) for k in 'xyz']);m[:3,3]=[getattr(t.m_LocalPosition,k) for k in 'xyz']
 m=np.eye(4) if mat is None else mat@m
 if 'MeshFilter' in comps and 'MeshRenderer' in comps and comps['MeshRenderer'].read().m_Enabled:
  mesh=comps['MeshFilter'].read().m_Mesh
  if mesh:
   mh=MeshHandler(mesh.read());mh.process()
   v=np.array(mh.m_Vertices)@m[:3,:3].T+m[:3,3]
   yield v,np.vstack(mh.get_triangles())
 for child in t.m_Children:
  yield from walk(child.read().m_GameObject.read(),m)
def save(key,go):
 a={}
 for i,(v,f) in enumerate(walk(go)):
  a['v'+str(i)]=v;a['f'+str(i)]=f
  if i<6:print(key,i,len(v),v.min(0).round(2),v.max(0).round(2))
 np.savez('vis'+key,**a)
for path,ids in [(root/'mods/Weapon Collection/weapon collection.namod',['35735','35335','35332']),(Path('D:/STEAM/steamapps/workshop/content/842780/2785961050/italian director set.namod'),['1950020','1950015','1950006','1950001'])]:
 e=UnityPy.load(str(path))
 for key in ids:
  matches=[k for k in e.container if k.endswith('/'+key+'.prefab')]
  if matches:save(key,e.container[matches[0]].read())
  else:print(key,[k for k in e.container if key in k][:1])
e=UnityPy.load(str(root/'globalgamemanagers'),str(root/'resources.assets'))
rm=dict(next(o.read().m_Container for o in e.objects if o.type.name=='ResourceManager'))
save('423',rm['parts/423'].read())

