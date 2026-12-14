import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import UnityPy
from UnityPy.helpers.MeshHelper import MeshHandler


def vector(value):
    return np.array([value.x, value.y, value.z])


def rotation(q):
    x, y, z, w = q.x, q.y, q.z, q.w
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)],
                     [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


def gather(data, output, ids):
    assets = data/'resources.assets'
    env = UnityPy.load(str(data/'globalgamemanagers'), str(assets))
    resources = next(o.read().m_Container for o in env.objects if o.type.name == 'ResourceManager')
    catalog = {f'parts/{i}': str(i) for i in ids}
    buffers = {}

    for name, pointer in resources:
        if name not in catalog:
            continue
        vertices, faces, normals = [], [], []

        def walk(obj, basis, origin, root=False):
            components = {c.component.deref().type.name: c.component.deref()
                          for c in obj.m_Component if c.component}
            transform = components['Transform'].read()
            if not root:
                origin = origin + basis @ vector(transform.m_LocalPosition)
                basis = basis @ rotation(transform.m_LocalRotation) @ np.diag(vector(transform.m_LocalScale))
            if 'MeshFilter' in components and 'MeshRenderer' in components:
                helper = MeshHandler(components['MeshFilter'].read().m_Mesh.read())
                helper.process()
                v = np.asarray(helper.m_Vertices) @ basis.T + origin
                n = np.asarray(helper.m_Normals) @ np.linalg.inv(basis)
                f = np.concatenate([np.asarray(f) for f in helper.get_triangles() if len(f)])
                vertices.append(v)
                faces.append(f + sum(len(p) for p in vertices[:-1]))
                normals.append(n)
            for child in transform.m_Children:
                node = child.read().m_GameObject.read()
                if node.m_IsActive:
                    walk(node, basis, origin)

        walk(pointer.read(), np.eye(3), np.zeros(3), True)
        buffers[catalog[name]+'_v'] = np.concatenate(vertices)
        buffers[catalog[name]+'_f'] = np.concatenate(faces)
        buffers[catalog[name]+'_n'] = np.concatenate(normals)

    assert all(f'{key}_f' in buffers for key in ids)
    np.savez_compressed(output, **buffers)
    with assets.open('rb') as stream:
        digest = sha256()
        while chunk := stream.read(1 << 20):
            digest.update(chunk)
    output.with_suffix('.json').write_text(json.dumps({
        'resources_path': str(assets), 'resources_sha256': digest.hexdigest(),
        'parts': {str(i): [len(buffers[f'{i}_v']), len(buffers[f'{i}_f'])] for i in ids},
    }, indent=2), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('ids', nargs='+', type=int)
    args = parser.parse_args()
    gather(args.data, args.output, args.ids)
