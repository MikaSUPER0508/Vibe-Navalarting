"""Look for whole rectangular blocks partitioned into horizontal 701 prisms."""
from collections import defaultdict
from itertools import combinations
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon, MultiPoint
from shapely.ops import unary_union

work = Path(__file__).resolve().parent
project = work.parents[1]
sys.path.insert(0, str(project / 'NavalArt_Agent_Kit/navalart-native-shipwright/scripts'))
from native_geometry import mesh


def sections(path):
    ship = ET.parse(path).find('ship')
    memberships = defaultdict(list)
    for group in ship.findall('partGroups/group'):
        for member in group.get('ids').split(','):
            memberships[int(member)].append(group.get('hotkey'))
    sections = defaultdict(dict)
    for part in ship.findall('part'):
        instance = int(part.get('instanceId'))
        if instance < 30000 or part.get('id') != '701':
            continue
        v = mesh(part)[0]
        y = v[:, 1]
        bounds = y.min(), y.max()
        front_back = [v[np.abs(y-level)<1e-6][:, [0,2]] for level in bounds]
        if any(len(q) != 4 for q in front_back):
            continue
        lo, hi = (MultiPoint(q).convex_hull for q in front_back)
        if lo.geom_type != 'Polygon' or hi.geom_type != 'Polygon' or lo.hausdorff_distance(hi)>2e-6:
            continue
        attrs = tuple(sorted((k,val) for k,val in part.attrib.items() if k!='instanceId'))
        appearance = tuple((node.tag,tuple(sorted(node.attrib.items()))) for node in part if node.tag not in ('scale','rotation','position','vertexData'))
        key = tuple(np.round(bounds,6)), attrs, appearance, tuple(memberships[instance])
        sections[key][instance] = hi
    return sections


def rectangular_unions(shapes):
    ids, polygons = list(shapes),list(shapes.values())
    tree = STRtree(polygons)
    points = np.unique(np.round([p for poly in polygons for p in list(poly.exterior.coords)[:-1]],5),axis=0)
    lookup = {tuple(q) for q in points}
    found = {}
    for corner in points:
        # Use the leftmost corner to enumerate every rectangle once.
        sides = points[(points[:,0] > corner[0]) | ((points[:,0] == corner[0]) & (points[:,1] > corner[1]))] - corner
        if not len(sides):
            continue
        lengths = np.linalg.norm(sides, axis=1)
        for j, side in enumerate(sides[:-1]):
            second = sides[j+1:]
            perpendicular = np.abs(second @ side) <= 2e-5*(lengths[j]+lengths[j+1:])
            for other in second[perpendicular]:
                across = corner+side+other
                if tuple(across.round(5)) not in lookup:
                    continue
                rect = Polygon([corner,corner+side,across,corner+other])
                if rect.area < 0.00001:
                    continue
                within = rect.buffer(1.8e-5,join_style=2)
                selected = [int(k) for k in tree.query(rect) if within.covers(polygons[k])]
                if len(selected) < 2:
                    continue
                pieces = [polygons[k] for k in selected]
                union = unary_union(pieces)
                delta = max(rect.symmetric_difference(union).area, sum(p.area for p in pieces)-union.area)
                if delta <= max(1e-8,rect.length*1.6e-6) and rect.hausdorff_distance(union)<1.8e-5:
                    members = tuple(sorted(ids[k] for k in selected))
                    found[members] = (members,rect.area,delta)
    return sorted(found.values(),key=lambda item:(-len(item[0]),-item[1]))


if __name__ == '__main__':
    for shape_group in sections(Path(sys.argv[1])).values():
        if len(shape_group)>1:
            for ids,area,delta in rectangular_unions(shape_group):
                print(ids, round(area,8),delta)
