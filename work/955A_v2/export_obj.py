import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re

import numpy as np

from core import HERE, digest, mesh, world
from geometry import read
from native_geometry import native701_sides, rotation


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-20)


def part_data(part, stock):
    kind = part.get('id')
    scale = np.array([float(part.find('scale').get(a)) for a in 'xyz'])
    if kind == '701':
        v, _ = mesh(part)
        v, f, n = native701_sides(v)
        return v, f, n, f
    if kind == '0':
        v, f = mesh(part)
        t = v[f]
        face_normals = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
        tube_faces = f[:48]
        smooth = np.zeros_like(v)
        for k in range(3):
            np.add.at(smooth, tube_faces[:,k], face_normals[:48])
        caps = unit(face_normals[48:].reshape(-1,2,3).sum(0))
        cap_indices = np.repeat(np.resize(np.array([len(v),len(v)+1]), len(f)-48)[:,None], 3, axis=1)
        return v, f, np.r_[unit(smooth),caps], np.r_[tube_faces,cap_indices]
    v = world(part, stock[kind+'_v'])
    f = stock[kind+'_f']
    n = unit((stock[kind+'_n']/scale) @ rotation(part.find('rotation')).T)
    t = v[f]
    alignment = np.einsum('ij,ij->i', np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]), n[f].mean(1))
    if np.count_nonzero(alignment<0) > np.count_nonzero(alignment>0):
        f = f[:,[0,2,1]]
    return v, f, n, f


def export(source, output):
    parts,groups = read(source)
    stock = np.load(HERE/'stock.npz')
    group_of = defaultdict(list)
    for name, ids in groups.items():
        for iid in ids:
            group_of[iid].append(re.sub('[^0-9A-Za-z_-]+','_',name))

    output.mkdir(parents=True, exist_ok=True)
    obj = output/(source.stem+'.obj')
    mtl = obj.with_suffix('.mtl')
    colors = {}
    vertex_count = normal_count = face_count = 0
    with obj.open('w', encoding='ascii', newline='\n') as stream:
        stream.write(f'# {source.stem}: model coordinates in metres, +Y up, +Z bow\n')
        stream.write(f'# NavalArt source SHA256 {digest(source)}\nmtllib {mtl.name}\n')
        for iid, part in parts.items():
            raw = part.find('color')
            rgb = raw.get('hex')[:6].upper()
            gloss = float(raw.get('gloss','0'))
            material = f'NA_{rgb}_{round(1000*gloss)}'
            colors[material] = (rgb,gloss)
            v,f,n,ni = part_data(part,stock)
            assert np.isfinite(v).all() and np.isfinite(n).all()
            assert (f>=0).all() and (f<len(v)).all() and (ni>=0).all() and (ni<len(n)).all()
            stream.write(f"o part_{iid}_{part.get('id')}\ng {' '.join(group_of[iid] or ['Ungrouped'])}\n")
            stream.write(f'usemtl {material}\n')
            for xyz in v:
                stream.write('v '+' '.join(f'{a:.9f}' for a in xyz)+'\n')
            for xyz in n:
                stream.write('vn '+' '.join(f'{a:.9f}' for a in xyz)+'\n')
            for verts, normals in zip(f+vertex_count+1, ni+normal_count+1):
                stream.write('f '+' '.join(f'{a}//{b}' for a,b in zip(verts,normals))+'\n')
            vertex_count += len(v)
            normal_count += len(n)
            face_count += len(f)
    with mtl.open('w', encoding='ascii', newline='\n') as stream:
        for name, (rgb,gloss) in sorted(colors.items()):
            color = ' '.join(f'{int(rgb[i:i+2],16)/255:.7f}' for i in (0,2,4))
            stream.write(f'newmtl {name}\nKd {color}\nNs {100*gloss:.3f}\nd 1\nillum 2\n\n')

    seen = Counter()
    with obj.open(encoding='ascii') as stream:
        for line in stream:
            token,*data = line.split()
            seen[token] += 1
            if token == 'f':
                for corner in data:
                    vi,nj = map(int,corner.split('//'))
                    assert 0 < vi <= seen['v'] and 0 < nj <= seen['vn']
            elif token == 'usemtl':
                assert data[0] in colors
    assert (seen['o'],seen['v'],seen['vn'],seen['f']) == (len(parts),vertex_count,normal_count,face_count)
    print(f'{obj.resolve()} | {len(parts)} objects, {vertex_count} vertices, {face_count} faces')
    print(f'{mtl.resolve()} | {len(colors)} materials')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    export(args.source,args.output)
