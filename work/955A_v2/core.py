from collections import defaultdict
from functools import lru_cache
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
V1 = HERE.parent/'955A'
ROOT = HERE.parents[1]
REFERENCE = ROOT/'outputs/955A/Reference/955A_Surfaced_68.81x.obj'
sys.path.insert(0, str(V1))
from assemble import digest, load_obj, triangles
from build import F, RadialBody, cross, make_round_hull, make_vertex_hull, mesh, volume
from survey import connected_faces, section

from native_geometry import rotation

HULL = '292D30'
SAIL = '272B2E'
PUMP = '24282A'


def vector(element, tag, default=0.):
    child = element.find(tag)
    return np.array([float(child.get(axis, default)) for axis in 'xyz'])


def world(part, v):
    return (v*vector(part, 'scale', 1.))@rotation(part.find('rotation')).T + vector(part, 'position')


class Source:
    def __init__(self, path=REFERENCE):
        self.path = path
        self.v, self.uv, self.n, self.objects = load_obj(path)

    @lru_cache(None)
    def corners(self, name):
        return triangles(self.objects[name][2])

    @lru_cache(None)
    def whole(self, name):
        return self.v[self.corners(name)[:, :, 0]-1]

    @lru_cache(None)
    def components(self, name):
        indices = self.corners(name)[:, :, 0]-1
        return [self.v[indices[g]] for g in connected_faces(self.v, indices)]


def fmt(x):
    return f'{float(x):.9g}'


class Ship:
    def __init__(self, base, *, excluded=None, description='955A V2 | fitted 0/701 hull and OBJ markings'):
        self.root = ET.parse(base).getroot()
        self.ship = self.root.find('ship')
        self.ship.set('description', description)
        self.groups = defaultdict(list)
        self.planned = {}
        self.next = max(int(p.get('instanceId')) for p in self.ship.findall('part')) + 1
        groups = self.ship.find('partGroups')
        if excluded is None:
            excluded = {'Main hull', 'Sail', 'Stern shroud', 'Stern hub'}
        remove_ids = set()
        for g in groups:
            ids = [int(s) for s in g.get('ids').split(',')]
            if g.get('name') in excluded:
                remove_ids.update(ids)
            else:
                self.groups[g.get('name')].extend(ids)
        for part in self.ship.findall('part'):
            if int(part.get('instanceId')) in remove_ids:
                self.ship.remove(part)
        self.ship.remove(groups)
        self.removed = sorted(remove_ids)

    def append(self, part, group):
        id = int(part.get('instanceId'))
        self.groups[group].append(id)
        self.ship.append(part)
        self.next += 1
        return id

    def vertices(self, group, fore, aft, color, physical=True):
        v = np.r_[fore, aft]
        if volume(v,F) < 0:
            v = v[[1,0,3,2,5,4,7,6]]
        front = v[F[:2]]
        if (np.cross(front[:,1]-front[:,0], front[:,2]-front[:,0])[:,2]<=0).any():
            raise ValueError(f'{group}, invalid front at {v.mean(0)}')
        part = make_vertex_hull(self.next, v, color, gloss=.12, armor=10,
                                physics=physical, decimals=7)
        self.planned[self.next] = v
        return self.append(part, group)

    def circular(self, group, a, ra, b, rb, color, physical=True):
        part = make_round_hull(self.next, a, ra, b, rb, color, gloss=.12, armor=10,
                               physics=physical, decimals=7)
        return self.append(part, group)

    def stock(self, group, id, position, angles, scale, color, physical=True):
        part = ET.Element('part', id=str(id), instanceId=str(self.next))
        if not physical:
            part.set('ignorePhysics', 'true')
        for tag, values in [('position', position), ('rotation', angles), ('scale',scale)]:
            ET.SubElement(part, tag, **dict(zip('xyz', map(fmt,values))))
        ET.SubElement(part, 'color', hex=color, gloss='.12')
        ET.SubElement(part, 'armor', value='10')
        return self.append(part, group)

    def write(self, path, *, limit=2800):
        if len(self.ship.findall('part')) > limit:
            raise ValueError(f'Part limit exceeded ({limit})')
        groups = ET.SubElement(self.ship, 'partGroups')
        for j, (name, ids) in enumerate(self.groups.items()):
            ET.SubElement(groups, 'group', name=name, hotkey=str(j) if j<10 else '-1',
                          primary=str(ids[0]), ids=','.join(map(str,ids)))
        ET.indent(self.root, space='  ')
        ET.ElementTree(self.root).write(path, encoding='utf-8', xml_declaration=True)
        return {name: len(ids) for name,ids in self.groups.items()}
