import argparse
from configparser import ConfigParser
from hashlib import sha256
import json
from pathlib import Path

import numpy as np


SCALE = 68.81
NAME = 'wp_ssbn_borei_a'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_config(path):
    config = ConfigParser(interpolation=None, strict=False, inline_comment_prefixes=('//',))
    config.read(path, encoding='utf-8-sig')
    return config


def load_obj(path):
    vertices, uv, normals, objects = [], [], [], {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        fields = line.split()
        if not fields:
            continue
        kind, *data = fields
        if kind == 'o':
            name = data[0]
            objects[name] = [[], [], []]
        elif kind == 'v':
            objects[name][0].append(len(vertices))
            vertices.append(list(map(float, data[:3])))
        elif kind == 'vt':
            uv.append(list(map(float, data[:2])))
        elif kind == 'vn':
            objects[name][1].append(len(normals))
            normals.append(list(map(float, data[:3])))
        elif kind == 'f':
            corners = [tuple(int(index) if index else 0 for index in s.split('/')) for s in data]
            objects[name][2].append(corners)
    return np.array(vertices), np.array(uv), np.array(normals), objects


def rotation(angles):
    a, b, c = np.radians(angles)
    x = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    y = np.array([[np.cos(b), 0, np.sin(b)], [0, 1, 0], [-np.sin(b), 0, np.cos(b)]])
    z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return y @ x @ z


def triangles(faces):
    return np.array([[f[0], f[j], f[j + 1]] for f in faces for j in range(1, len(f) - 1)])


def assemble(source, target):
    package = source.parent.parent.parent
    pose_path = package / 'vessels' / (NAME + '.ini')
    anim_path = package / 'animations' / ('animations_' + NAME + '.ini')
    config, animations = read_config(pose_path), read_config(anim_path)
    vertices, uv, normals, objects = load_obj(source)
    target.mkdir(parents=True, exist_ok=True)
    textures = {}
    for slot in ('MainTex', 'BumpMap', 'SpecTex'):
        path = source.with_name(NAME + '_mat_' + slot + '.png')
        (target / path.name).write_bytes(path.read_bytes())
        textures[slot] = path
    mat_path = source.with_name(NAME + '_mat.ini')
    (target / '955A.mtl').write_text(
        'newmtl 955A\nKa 1 1 1\nKd 1 1 1\nKs .2 .2 .2\nNs 16\nillum 2\n'
        f"map_Kd {textures['MainTex'].name}\n"
        f"map_Ks {textures['SpecTex'].name}\n"
        f"map_Bump {textures['BumpMap'].name}\n", encoding='ascii')
    metadata = {'scale': SCALE, 'axes': '+X starboard, +Y up, +Z bow',
                'source': {str(p): digest(p) for p in
                           (source, pose_path, anim_path, mat_path, *textures.values())},
                'poses': {}}
    for state in ('Surfaced', 'Submerged'):
        opposite = 'Submerged' if state == 'Surfaced' else 'Surfaced'
        inactive = {'Sail_' + opposite}
        if state == 'Submerged':
            inactive.add('Flagpost')
        v, n = vertices.copy(), normals.copy()
        spec = metadata['poses'][state] = {'alternate_objects': sorted(inactive), 'objects': {}}
        for name, (v_ids, n_ids, faces) in objects.items():
            section = config[name] if name in config else {}
            pos = list(map(float, section.get('Position', '0,0,0').split(',')))
            angles = list(map(float, section.get('Rotation', '0,0,0').split(',')))
            if state == 'Surfaced' and name.startswith('Fwd_Door_'):
                angles = [0., 0., 0.]
            if state == 'Surfaced' and name.startswith('Fwd_Plane_'):
                side = name.rsplit('_', 1)[-1]
                pos[0] = float(animations['Retract_Fwd_Plane_' + side]['PositionX2'])
            basis = rotation(angles)
            v[v_ids] = (vertices[v_ids] @ basis.T + pos) * SCALE
            n[n_ids] = normals[n_ids] @ basis.T
            face_ids = set(c[0] - 1 for f in faces for c in f)
            if not face_ids.issubset(v_ids):
                raise ValueError(f'Object {name} has shared vertices across different poses')
            spec['objects'][name] = {
                'position_source': pos, 'rotation_zxy_degrees': angles,
                'bounds_m': [v[v_ids].min(0).tolist(), v[v_ids].max(0).tolist()],
                'face_count': len(faces),
            }
        out = target / f'955A_{state}_68.81x.obj'
        with out.open('w', encoding='ascii', newline='\n') as f:
            f.write(f'# 955A {state} / m / +Y up / +Z bow\nmtllib 955A.mtl\n')
            for pt in uv:
                f.write('vt ' + ' '.join(f'{x:.9f}' for x in pt) + '\n')
            vertex_offset = normal_offset = 0
            for name, (v_ids, n_ids, faces) in objects.items():
                if name in inactive:
                    continue
                f.write(f'o {name}\nusemtl 955A\n')
                index_v = {old + 1: vertex_offset + i for i, old in enumerate(v_ids, 1)}
                index_n = {old + 1: normal_offset + i for i, old in enumerate(n_ids, 1)}
                for kind, points in [('v', v[v_ids]), ('vn', n[n_ids])]:
                    for pt in points:
                        f.write(kind + ' ' + ' '.join(f'{x:.9f}' for x in pt) + '\n')
                for face in faces:
                    f.write('f ' + ' '.join(f'{index_v[a]}/{b}/{index_n[c]}' for a, b, c in face) + '\n')
                vertex_offset += len(v_ids)
                normal_offset += len(n_ids)
        spec['sha256'] = digest(out)
    (target / 'Assembly.json').write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('target', type=Path)
    args = parser.parse_args()
    assemble(args.source.resolve(), args.target.resolve())
