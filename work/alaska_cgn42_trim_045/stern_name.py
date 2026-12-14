from pathlib import Path
from itertools import combinations
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

D = Path(__file__).resolve().parent
for path in (Path.home()/'.codex/skills/navalart-native-shipwright/scripts',
             D.parent/'alaska_cgn42_rails', D.parent/'alaska_hull'/'deps'):
    sys.path.insert(0,str(path))
import native_geometry as native
import upgrade  # Provides the local dependency paths for the existing glyph tools.
from glyph_tiles import orient_701, polygons, quad_areas
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

TEXT = 'ALASKA'
COLOR = 'E2E2E2'
BASELINE = 5.75
GLYPH_SCALE = .67
SPACING = .080
CENTER = .048  # Keeps the narrow centerline ridge between two letters.
RELIEF = .001
INSET = .002
IDS = dict(A=1167, L=1178, S=1185, K=1177)
GROUP_NAME = 'Stern name ALASKA'


def shapes():
    """Build the painted outlines in stern screen coordinates [X, Y]."""
    name = []
    cursor = 0.
    with np.load(D/'stern_stock_glyphs.npz') as stock:
        for key in TEXT:
            tris = stock[key]*[-GLYPH_SCALE,GLYPH_SCALE]
            low, high = tris[...,0].min(), tris[...,0].max()
            name.append(tris+[cursor-low, BASELINE])
            cursor += high-low+SPACING
    offset = (cursor-SPACING)*.5-CENTER
    return [unary_union([Polygon(t) for t in tris-[offset, 0.]]) for tris in name]


def shell_geometry(parts):
    result = []
    for instance, p in parts.items():
        if p.get('id') not in ('0','701') or p.get('ignorePhysics') == 'true':
            continue
        v, f = native.mesh(p)
        if v[:,2].min() > -99. or v[:,1].max() < 0 or np.abs(v[:,0]).min()>12.:
            continue
        result.append((instance,p.find('color').get('hex')[:6],v[f]))
    return result


def support_planes(shell, bounds):
    support = []
    outline = box(*bounds)
    for instance, _, faces in shell:
        for tri in faces:
            if np.cross(tri[1]-tri[0],tri[2]-tri[0])[2] >= -1e-8:
                continue
            xy = tri[:,:2]
            patch = Polygon(xy).intersection(outline)
            if patch.area < 1e-8:
                continue
            z = np.linalg.solve(np.c_[xy,np.ones(3)],tri[:,2])
            support.append((z,patch,instance))
    # Build from aft to forward. Remove each already covered area once.
    support.sort(key=lambda s: float(s[0]@np.r_[s[1].centroid.coords[0],1.]))
    cleaned = []
    covered = Polygon()
    for plane, area, instance in support:
        overlap = area.intersection(covered)
        if overlap.area > 1e-8:
            # Throughout the overlap, the outermost surface is already claimed.
            for prior_plane, prior, _ in cleaned:
                for piece in polygons(overlap.intersection(prior)):
                    q = np.asarray(piece.exterior.coords)
                    assert min(np.c_[q,np.ones(len(q))]@(plane-prior_plane)) > -1e-4
        region = area.difference(covered)
        if region.area > 1e-9:
            cleaned.append((plane,region,instance))
            covered = covered.union(region)
    return cleaned


def part_from_patch(instance, xy, plane):
    x, y = xy.T
    z = np.c_[xy,np.ones(len(xy))]@plane
    # Extrude through the shell along the viewing axis, keeping a common seam.
    inner = np.c_[x,y,z+INSET]
    outer = np.c_[x,y,z-RELIEF]
    v = orient_701(np.vstack((inner[[0,1,3,2]],outer[[0,1,3,2]])))
    return native.make_vertex_hull(instance,v,color=COLOR,armor=5,physics=False,decimals=8)


def add_name(ship, parts):
    """Append the conformal paint tiles and their own editable group."""
    letters = shapes()
    footprint = unary_union(letters)
    shell = shell_geometry(parts)
    support = support_planes(shell, footprint.bounds)
    covered = unary_union([p for _,p,_ in support])
    assert footprint.difference(covered).area < 1e-5
    ids = []
    support_ids = set()
    tiles = []
    i = max(5999, max(parts))+1
    part_index = len(ship.findall('part'))
    for letter in letters:
        current = []
        for plane, panel, backing in support:
            for area in polygons(letter.intersection(panel)):
                for xy in quad_areas(area.simplify(2e-8,preserve_topology=True)):
                    if Polygon(xy).area < 1e-8:
                        continue
                    part = part_from_patch(i,xy,plane)
                    ship.insert(part_index,part)
                    parts[i] = part
                    current.append(i)
                    tiles.append(i)
                    support_ids.add(backing)
                    i += 1
                    part_index += 1
        assert current
        ids.append(current)
    groups = ship.find('partGroups')
    assert not any(q.get('name') == GROUP_NAME for q in groups)
    ET.SubElement(groups,'group',name=GROUP_NAME,hotkey='-1',primary=str(tiles[0]),
                  ids=','.join(map(str,tiles)))
    return dict(name=TEXT, stock_ids=IDS, ids=tiles, by_letter=ids,
                shell_ids=sorted(support_ids), color=COLOR, group=GROUP_NAME)


def verify_name(parts, name):
    outlines = shapes()
    shell = shell_geometry({i:p for i,p in parts.items() if i not in name['ids']})
    triangles = np.concatenate([t for _,_,t in shell])
    points = {}
    expected_projection = []
    max_face_error = max_back_error = max_seam_error = 0.
    for ids, outline in zip(name['by_letter'], outlines, strict=True):
        actual_area = []
        for j in ids:
            part = parts[j]
            assert part.get('ignorePhysics') == 'true'
            v,f = native.mesh(part)
            assert native.volume(v,f) > 1e-10
            normals = np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
            assert (normals[:2,2] > 0).all() and v[:4,2].mean()>v[4:,2].mean()
            outer = v[f[2:4]]
            actual_area.extend(Polygon(q[:,:2]) for q in outer)
            for point in np.vstack([v,outer.mean(axis=1)]):
                start = np.array([point[0],point[1],-130.])
                hits = native.ray_hits(start,[0.,0.,1.],triangles)
                assert len(hits), (j, point)
                offset = point[2]-(hits[0]+start[2])
                if offset < 0:
                    max_face_error = max(max_face_error,abs(offset+RELIEF))
                else:
                    max_back_error = max(max_back_error,abs(offset-INSET))
            for point in v:
                points.setdefault(tuple(np.round(point[:2],5)),[]).append(point)
        expected_projection.append(float(outline.symmetric_difference(unary_union(actual_area)).area))
    for coincident in points.values():
        for a,b in combinations(coincident,2):
            d = float(np.linalg.norm(a-b))
            if abs(d-(RELIEF+INSET))<.00015:
                continue
            max_seam_error = max(max_seam_error,d)
    assert max(max_face_error,max_back_error,max_seam_error)<.001
    assert sum(expected_projection)<1e-5
    footprint = unary_union(outlines)
    lo,y,hi,Y = footprint.bounds
    return dict(**name,width_m=hi-lo,height_m=Y-y,baseline_y_m=BASELINE,
                relief_mm=RELIEF*1e3,inset_mm=INSET*1e3,checked_parts=len(name['ids']),
                max_relief_fit_error_mm=max_face_error*1e3, max_inset_fit_error_mm=max_back_error*1e3,
                max_shared_vertex_gap_mm=max_seam_error*1e3,outline_area_error_m2=sum(expected_projection))


def make_preview(parts, name, target):
    """Rasterize the actual stored shell and inscription from an aft view."""
    from PIL import Image, ImageColor

    width, height = 1240, 720
    pixels = np.full((height,width,3),[221,231,236],np.uint8)
    depth = np.full((height,width),np.inf)
    scale = 76.
    origin = np.array([width/2,height*.9])
    glyphs = set(name['ids'])
    surfaces = shell_geometry(parts)
    for i in glyphs:
        v, f = native.mesh(parts[i])
        surfaces.append((i,COLOR,v[f]))
    for instance, paint, triangles in surfaces:
        base = np.asarray(ImageColor.getrgb('#'+paint),dtype=float)
        for t in triangles:
            n = np.cross(t[1]-t[0],t[2]-t[0])
            if n[2]>=-1e-10:
                continue
            q = origin+t[:,:2]*[scale,-scale]
            lower = np.maximum(np.floor(q.min(axis=0)).astype(int),0)
            upper = np.minimum(np.ceil(q.max(axis=0)).astype(int),[width,height])
            x0,y0 = lower
            x1,y1 = upper
            if x0>=x1 or y0>=y1:
                continue
            yy,xx = np.mgrid[y0:y1,x0:x1]
            xy = np.stack([xx+.5,yy+.5],axis=-1)
            u,v = np.moveaxis((xy-q[0]) @ np.linalg.inv(q[1:]-q[0]),-1,0)
            z=t[0,2]+(t[1,2]-t[0,2])*u+(t[2,2]-t[0,2])*v
            draw = (u>=0)&(v>=0)&(u+v<=1)&(z<depth[y0:y1,x0:x1])
            depth[y0:y1,x0:x1][draw] = z[draw]
            lit = .84+.16*np.clip((n/np.linalg.norm(n))@[-.3,.5,-.78],0,1)
            pixels[y0:y1,x0:x1][draw] = np.round(lit*base).astype(np.uint8)
    render = Image.fromarray(pixels)
    render.save(target)


if __name__ == '__main__':
    tree = ET.parse(D/'input.na')
    ship = tree.getroot().find('ship')
    parts = {int(p.get('instanceId')):p for p in ship.findall('part')}
    manifest = add_name(ship, parts)
    final = ET.fromstring(ET.tostring(tree.getroot(),encoding='utf-8')).find('ship')
    parts = {int(p.get('instanceId')):p for p in final.findall('part')}
    report = verify_name(parts,manifest)
    make_preview(parts,manifest,D/'stern_name_preview.png')
    (D/'stern_name_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report))

