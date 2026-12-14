from collections import defaultdict
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from core import HERE, mesh, world
from native_geometry import native701_sides, rotation


def read(path):
    model = ET.parse(path)
    parts = {int(p.get('instanceId')):p for p in model.findall('./ship/part')}
    groups = {g.get('name'):list(map(int,g.get('ids').split(',')))
              for g in model.findall('./ship/partGroups/group')}
    return parts,groups


def part_mesh(part, stock):
    key = part.get('id')
    if key in ('0','701'):
        v,f = mesh(part)
        if key == '701':
            _, nos, n = native701_sides(v)
            return v,f,n[nos].mean(1)
        tri = v[f]
        n = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        return v,f,n
    scale = np.array([float(part.find('scale').get(k)) for k in 'xyz'])
    v = world(part,stock[key+'_v'])
    n = (stock[key+'_n']/scale) @ rotation(part.find('rotation')).T
    f = stock[key+'_f']
    return v,f,n[f].mean(1)


def geometry(path):
    parts, groups = read(path)
    stock = np.load(HERE/'stock.npz')
    result = defaultdict(list)
    for name, ids in groups.items():
        for key in ids:
            part = parts[key]
            v,f,n = part_mesh(part,stock)
            tint = np.array(list(bytes.fromhex(part.find('color').get('hex')[:6])))
            result[name].append((v[f],np.broadcast_to(tint,(len(f),3)),n))
    return {name:tuple(np.concatenate(data) for data in zip(*values)) for name,values in result.items()}
