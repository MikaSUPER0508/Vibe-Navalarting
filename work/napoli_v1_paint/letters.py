from base import *
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler
g=Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
e=UnityPy.load(str(g/'globalgamemanagers'),str(g/'resources.assets'))
rm=dict(next(o.read().m_Container for o in e.objects if o.type.name=='ResourceManager'))
data={}
for c in 'NAPOLI':
 go=rm['parts/'+str(ord(c)+1102)].read()
 mf=next(i.component.read() for i in go.m_Component if i.component.deref().type.name=='MeshFilter')
 m=MeshHandler(mf.m_Mesh.read());m.process()
 v=np.array(m.m_Vertices);f=np.array(m.get_triangles()[0]);print(c,v.min(0),v.max(0),f.shape)
 data[c]=v;data[c+'f']=f
np.savez('letters',**data)
