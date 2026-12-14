from pathlib import Path
import os

from survey_v34 import D, np
from prefab import UnityPy, MeshHandler, mat, vec

TYPES = (5, 7, 16, 39, 75, 115, 124, 275, 278, 282, 306, 315, 317, 318,
         345, 346, 347, 348, 349, 351, 355, 356, 357, 358, 359, 361, 362,
         415, 436, 537, 540, 541, 544, 726, 727, 787, 788, 791, 793, 794,
         796, 797, 798, 800, 802, 803, 808, 812, 857, 858, 1078, 1091, 1092,
         1147, 1148, 1200, 1241, 1245, 1246, 1252, 1261, 1264, 1270, 1285, 1286,
         1288, 1289, 1291, 1314, 1422, 1502, 1503, 1504, 1513, 1514, 1515,
         1516, 1652, 1653)


def extract():
    location = Path(os.environ.get('NAVALART_DATA','D:/Steam/steamapps/common/NavalArt/NavalArt_Data'))
    env = UnityPy.load(str(location/'globalgamemanagers'),str(location/'resources.assets'))
    assets = dict(next(o.read().m_Container for o in env.objects if o.type.name=='ResourceManager'))

    def walk(obj, frame, offset, root=False):
        if not obj.m_IsActive:
            return
        components = [entry.component.deref() for entry in obj.m_Component if entry.component]
        transform = next(item.read() for item in components if item.type.name=='Transform')
        if not root:
            offset = offset + frame@vec(transform.m_LocalPosition)
            frame = frame@mat(transform.m_LocalRotation)@np.diag(vec(transform.m_LocalScale))
        if any(c.type.name=='MeshRenderer' and c.read().m_Enabled for c in components):
            for entry in components:
                if entry.type.name!='MeshFilter' or not (pointer:=entry.read().m_Mesh):
                    continue
                mesh = MeshHandler(pointer.read())
                mesh.process()
                vertices = np.asarray(mesh.m_Vertices)@frame.T + offset
                faces = np.array([f for sub in mesh.get_triangles() for f in sub])
                if len(faces):
                    yield vertices[faces]
        for child in transform.m_Children:
            yield from walk(child.read().m_GameObject.read(),frame,offset)

    stock = dict(np.load(D.parent/'alaska_faces/stock.npz'))
    for key in TYPES:
        path = f'parts/{key}'
        if path not in assets or str(key) in stock:
            continue
        meshes = list(walk(assets[path].read(),np.eye(3),np.zeros(3),True))
        if meshes:
            stock[str(key)] = np.concatenate(meshes)
    np.savez_compressed(D/'stock.npz',**stock)


if __name__ == '__main__':
    extract()
