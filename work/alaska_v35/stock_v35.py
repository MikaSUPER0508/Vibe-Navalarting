from pathlib import Path
import os

from survey_v35 import D, V34, np
from prefab import UnityPy, MeshHandler, mat, vec

EXTRA=(10,54,70,75,84,172,184,190,228,227,313,315,317,436,415,538,539,666,
       717,718,726,791,793,794,797,800,802,803,804,805,806,807,808,809,810,811,
       812,813,814,815,887,954,961,1040,1041,1051,1099,1100,1101,1148,1149,1150,
       1151,1153,1200,1239,1240,1247,1248,1252,1257,1260,1261,1262,1263,1270,
       1285,1286,1287,1288,1289,1290,1291,1292,1340,1422,1509,1651,1652,1653,1657)


def extract():
    game=Path(os.environ.get('NAVALART_DATA','D:/Steam/steamapps/common/NavalArt/NavalArt_Data'))
    env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
    available=dict(next(o.read().m_Container for o in env.objects if o.type.name=='ResourceManager'))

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

    stock=dict(np.load(V34/'stock.npz'))
    for key in EXTRA:
        if str(key) in stock or (path:=f'parts/{key}') not in available:
            continue
        triangles=list(walk(available[path].read(),np.eye(3),np.zeros(3),True))
        if triangles:
            stock[str(key)]=np.concatenate(triangles)
    np.savez_compressed(D/'stock.npz',**stock)


if __name__=='__main__':
    extract()
