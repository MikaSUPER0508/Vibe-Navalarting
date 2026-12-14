from pathlib import Path
import os
import sys
import numpy as np

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'alaska_v3'))
from prefab import UnityPy, MeshHandler, mat, vec

parts={1167:'A',1177:'K',1178:'L',1185:'S'}
game=Path(os.environ.get('NAVALART_DATA','D:/Steam/steamapps/common/NavalArt/NavalArt_Data'))
env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
resources=dict(next(o.read().m_Container for o in env.objects if o.type.name=='ResourceManager'))

def walk(obj, frame, offset, root=False):
    if not obj.m_IsActive:
        return
    components=[entry.component.deref() for entry in obj.m_Component if entry.component]
    transform=next(item.read() for item in components if item.type.name=='Transform')
    if not root:
        offset=offset+frame@vec(transform.m_LocalPosition)
        frame=frame@mat(transform.m_LocalRotation)@np.diag(vec(transform.m_LocalScale))
    if any(c.type.name=='MeshRenderer' and c.read().m_Enabled for c in components):
        for c in components:
            if c.type.name!='MeshFilter' or not (asset:=c.read().m_Mesh):
                continue
            mesh=MeshHandler(asset.read()); mesh.process()
            v=np.asarray(mesh.m_Vertices)@frame.T+offset
            faces=np.array([f for sub in mesh.get_triangles() for f in sub])
            if len(faces):
                yield v[faces]
    for child in transform.m_Children:
        yield from walk(child.read().m_GameObject.read(),frame,offset)

out={}
for code,name in parts.items():
    t=np.concatenate(list(walk(resources[f'parts/{code}'].read(),np.eye(3),np.zeros(3),True)))
    cap=t[(np.abs(t[...,2]-t[...,2].max())<.00002).all(1),:,:2]
    print(code, name, len(t), len(cap),t.reshape(-1,3).min(0), t.reshape(-1,3).max(0))
    assert len(cap)
    out[name]=cap
np.savez_compressed(D/'stern_stock_glyphs.npz',**out)
