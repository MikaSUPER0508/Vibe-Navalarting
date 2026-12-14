from pathlib import Path
from collections import defaultdict
import json
import struct

import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler


HERE = Path(__file__).resolve().parent
DATA = Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
OBJ = Path('E:/海军素材/模型/洛杉矶I/洛杉矶I.obj')


def obj_part(path, names):
    objects = defaultdict(list)
    name = None
    vertices = []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        fields = line.split()
        if not fields:
            continue
        tag = fields[0]
        if tag == 'o':
            name = fields[1].split('los_angeles_')[-1]
        elif tag == 'v':
            vertices.append(list(map(float, fields[1:4])))
        elif tag == 'f' and name in names:
            refs = [int(f.split('/')[0]) - 1 for f in fields[1:]]
            objects[name].extend([refs[0], refs[i], refs[i + 1]] for i in range(1, len(refs) - 1))
    return {name: np.asarray(vertices)[faces] * 68.81 for name, faces in objects.items()}


def vec(obj):
    return np.array((obj.x, obj.y, obj.z), dtype=float)


def quaternion(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return np.array(((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
                     (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
                     (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y))))


def stock_meshes():
    env = UnityPy.load(str(DATA / 'globalgamemanagers'), str(DATA / 'resources.assets'))
    containers = next(o.read().m_Container for o in env.objects if o.type.name == 'ResourceManager')
    renames = {'7', '48', '49', '114', '225'}
    props, metadata = {}, {}
    for path, pointer in containers:
        if path not in {f'parts/{i}' for i in renames}:
            continue
        key = path.split('/')[-1]
        go = pointer.read()
        pieces, fields = [], []

        def walk(obj, M, t, root=False):
            components = {c.component.deref().type.name: c.component.deref() for c in obj.m_Component if c.component}
            tr = components['Transform'].read()
            if not root:
                t = t + M @ vec(tr.m_LocalPosition)
                M = M @ quaternion(tr.m_LocalRotation) @ np.diag(vec(tr.m_LocalScale))
            if 'MeshFilter' in components and 'MeshRenderer' in components:
                mesh = components['MeshFilter'].read().m_Mesh.read()
                mh = MeshHandler(mesh)
                mh.process()
                points = np.asarray(mh.m_Vertices) @ M.T + t
                for submesh, idx in enumerate(mh.get_triangles()):
                    if len(idx):
                        pieces.append(points[idx])
                        fields.append((obj.m_Name, mesh.m_Name, submesh, len(idx)))
            for child in tr.m_Children:
                node = child.read().m_GameObject.read()
                if node.m_IsActive:
                    walk(node, M, t)

        walk(go, np.eye(3), np.zeros(3), root=True)
        props[key] = np.concatenate(pieces)
        rpm = None
        for comp in go.m_Component:
            if not comp.component or comp.component.type.name != 'MonoBehaviour':
                continue
            ob = comp.component.deref()
            mono = ob.parse_as_object(check_read=False)
            if mono.m_Script.read().m_ClassName == 'Part_Propeller':
                raw = ob.get_raw_data()
                rpm = struct.unpack_from('<f', raw, 72)[0]
                break
        metadata[key] = {'rpm_field': rpm, 'meshes': fields}
    assert set(props) == renames
    return props, metadata


if __name__ == '__main__':
    source = obj_part(OBJ, {'prop_6', '5', 'rudders_7', 'sternplanes_9'})
    stock, metadata = stock_meshes()
    for k, m in stock.items():
        p = m.reshape(-1, 3)
        print(k, metadata[k], p.min(0), p.max(0), 'radius', np.linalg.norm(p[:, :2], axis=1).max())
    np.savez_compressed(HERE / 'prop_meshes.npz', **source, **{f'stock{k}': v for k, v in stock.items()})
    (HERE / 'prop_prefabs.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
