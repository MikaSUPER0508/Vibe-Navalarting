from collections import defaultdict
from itertools import permutations, product
from pathlib import Path
import copy
import csv
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

from anchor_probe import boundaries
from probe import parts
from sections import source_arrays, cut, crossings
from survey import WORK, PROJECT, ng, sha, bounds


HULL, WATER, FLOOR, DECK, RIM, ANCHOR, _, SHAFTS, _ = parts()[1]
J_BOW, J_AFT, HAWSE_START, HAWSE_END = 121.5, -120.0, 128.45, 137.1
HAWSE_BOTTOM = 3.0775
PAINT = {HULL: '6F7275', FLOOR: '636A6C', DECK: '636A6C', RIM: '6F7275', ANCHOR: '636A6C'}
OUT = WORK


def axis_normals(v):
    t = v[ng.F].reshape(6, 2, 3, 3)
    return np.cross(t[:, :, 1] - t[:, :, 0], t[:, :, 2] - t[:, :, 0])


def cube_orders():
    native = np.array([(z,y,x) for z,y,x in product(range(2), repeat=3)])
    return np.array([np.ravel_multi_index((native[:, axes] ^ flip).T, (2,2,2))
                     for axes in permutations(range(3)) for flip in product(range(2), repeat=3)])


ORDERS = cube_orders()


def ordered_cube(points):
    # The array specifies the six physical faces. Only cube symmetries are tried.
    v = np.asarray(points).reshape(8, 3)[ORDERS]
    f = v[:, ng.F]
    normal = np.cross(f[:, :, 1] - f[:, :, 0], f[:, :, 2] - f[:, :, 0])
    vol = np.einsum('ijk,ijk->ij', f[:, :, 0] - v.mean(1)[:, None], normal).sum(1) / 6
    forward = v[:, :4, 2].mean(1) - v[:, 4:, 2].mean(1)
    front = normal[:, :2].sum(1)
    valid = (vol > 1.e-8) & (forward > 1.e-7) & (front[:, 2] > 1.e-8)
    score = front[:, 2] / np.maximum(1.e-10, np.linalg.norm(front, axis=1))
    # Face pairs that fold back against each other indicate a bad diagonal or cell.
    side = normal.reshape(-1, 6, 2, 3)
    bad = np.einsum('ijk,ijk->ij', side[:, :, 0], side[:, :, 1]) < -1.e-9
    score -= 2 * bad.sum(1)
    if not valid.any():
        raise ValueError(f'Cannot map positive-volume cell with forward face: {np.round(points,4).tolist()}')
    return v[np.argmax(np.where(valid, score, -np.inf))]


class Build:
    def __init__(self):
        self.by_id, self.original_groups = parts()
        self.attrs = {name: dict(self.by_id[ids[0]].attrib) for name, ids in self.original_groups.items()}
        self.new = defaultdict(list)
        self.removed = defaultdict(set)
        self.instance = max(map(int, self.by_id)) + 1
        self.audit = {}

    def add(self, stage, group, vertices, color=None, wooden=False, decorative=False, standard=False):
        vertices = np.asarray(vertices).reshape(8, 3)
        if not standard:
            vertices = ordered_cube(vertices)
        e = ng.make_vertex_hull(self.instance, vertices, color or PAINT[group], armor=0,
                                physics=not decorative and self.attrs[group].get('ignorePhysics') != 'true')
        if wooden:
            e.find('color').set('deckType', 'Wooden')
        self.new[stage].append((group, e))
        self.instance += 1
        return e

    def add_stock(self, stage, group, part_id, center, frame, scale, color):
        e=ET.Element('part',id=str(part_id),instanceId=str(self.instance))
        angles=np.degrees([math.asin(-frame[1,2]), math.atan2(frame[0,2],frame[2,2]),
                           math.atan2(frame[1,0],frame[1,1])])
        for label, values in (('position',center),('rotation',angles),('scale',scale)):
            ET.SubElement(e,label,**{axis:ng.fmt(value) for axis,value in zip('xyz',values)})
        ET.SubElement(e,'color',hex=color,gloss='0')
        ET.SubElement(e,'armor',value='0')
        self.new[stage].append((group,e))
        self.instance += 1
        return e

    def remove_ends(self):
        for name in (HULL, WATER, FLOOR, DECK, RIM, ANCHOR):
            for i in self.original_groups[name]:
                points, _ = ng.mesh(self.by_id[i]); lo, hi = points[:, 2].min(), points[:, 2].max()
                stage = ('Bow' if lo >= J_BOW - .00005 and hi > J_BOW + .00005 else
                         'Stern' if hi <= J_AFT + .00005 and lo < J_AFT - .00005 else None)
                if i == '158':
                    stage = 'Stern'
                if stage:
                    if name == ANCHOR or (stage == 'Bow' and name in (DECK, RIM, FLOOR) and
                                          lo >= HAWSE_START - .00005 and hi <= HAWSE_END + .00005):
                        stage = 'Hawse'
                    self.removed[stage].add(i)

    def export(self, filename, stages, shell_only=False):
        root = ET.parse(WORK / 'Input_V3.na').getroot()
        ship = root.find('ship')
        removed = set().union(*(self.removed[k] for k in stages))
        added = defaultdict(list)
        for e in ship.findall('part'):
            if e.get('instanceId') in removed:
                ship.remove(e)
        pg = ship.find('partGroups')
        for stage in stages:
            for name, e in self.new[stage]:
                if shell_only and e.get('id') not in ('0','701'):
                    continue
                ship.insert(list(ship).index(pg), copy.deepcopy(e))
                added[name].append(e.get('instanceId'))
        for g in pg.findall('group'):
            ids = [i for i in g.get('ids').split(',') if i not in removed] + added[g.get('name')]
            g.set('ids', ','.join(ids))
            if g.get('primary') not in ids:
                g.set('primary', ids[0])
        ship.set('description', '施里芬 船体阶段1 V4' + (' Hull' if shell_only else ' / '+stages[0] if len(stages)!=3 else ''))
        ET.indent(root, space='  ')
        p = OUT / filename
        ET.ElementTree(root).write(p, encoding='utf-8')
        return len(ship.findall('part'))


class EndShape:
    def __init__(self, triangles, deck, direction, join, join_rows, roof_world):
        self.t = triangles
        self.deck = deck
        self.direction = direction
        self.join = join
        self.join_rows = join_rows
        self.roof_at_join = roof_world
        self.opening_top = 8.902 if direction > 0 else 5.58

    def deck_y(self, z):
        if self.direction > 0:
            # Wooden deck and integral steel nose are separate source surfaces.
            return np.interp(z, [121.5,128.45,131.0,133.6,137.1,139.5,141.5,143.03,143.673],
                             [self.roof_at_join,8.464,8.581,8.700,8.875,9.012,9.108,9.175,9.196])
        return np.interp(z, [-138.5,-137.5,-136.7,-135.4,-132,-120], [5.67,5.67,5.67,5.604,5.58,self.roof_at_join])

    def span(self, y):
        return cut(self.t, 1, y)

    def end_at(self, y):
        s = self.span(y).reshape(-1, 3)
        extreme = s[np.argmax(self.direction * s[:,2]), 2]
        if self.direction < 0 and y > 1.9:
            # Do not splice around the stern centerline aperture as though it were a hull end.
            near = s[abs(s[:,0]) < .055]
            if len(near):
                extreme = near[:,2].min()
        return extreme

    def width(self, y, z, side=1, edge=False):
        area = cut(self.t, 2, z + (1.e-6 if self.direction < 0 else -1.e-6))
        values = crossings(area, 1, [y], 0)[0] * side
        if len(values) and max(values) >= 0:
            return max(.0002, max(values))
        if edge and len(area):
            close = area.reshape(-1,3)
            return max(.0002, float(max(close[abs(close[:,1] - y) < .14,0] * side, default=0.0)))
        return .0002

    def face(self, y, z, roof=False, fraction=1, side=1):
        if roof:
            y = self.deck_y(z) - .11
        real = self.width(y, z, side, roof)
        if abs(z - self.join) < .00002:
            return self.join_rows[y][0 if side < 0 else 1] if y in self.join_rows else side * real
        if y in self.join_rows and fraction < 1:
            old = self.join_rows[y][0 if side < 0 else 1]
            base = self.width(y, self.join, side, roof)
            real += (1-fraction)*(old*side - base)
        return side * max(.0002,real)


def compatible_join(build, z, direction):
    out = {}
    for name in (HULL, WATER):
        for i in build.original_groups[name]:
            v, _ = ng.mesh(build.by_id[i])
            face = v[:4] if direction > 0 else v[4:]
            if abs(face[:,2] - z).max() < .00005 and np.any((v[:,2] - z)*direction < -.02):
                for a,b in ((0,1),(2,3)):
                    assert abs(face[a,1]-face[b,1])<.0001
                    key = round(face[a,1],5)
                    out[key] = (face[a,0],face[b,0])
    return out


def level_color(y0, y1):
    y = (y0+y1)*.5
    for end, col in ((-1.04,'6E5041'),(-.52,'6C5245'),(0,'69564B'),(.52,'655A54'),(1.04,'625E5C')):
        if y < end-1.e-8:
            return (HULL if end == -1.04 else WATER), col
    return HULL, '6F7275'


def longitudinal_deck(build, stage, stations, t_edges, thickness_width, wooden):
    for j, (edge_a, edge_b) in enumerate(zip(t_edges, t_edges[1:])):
        z_a,z_b = stations[j:j+2]
        if stage == 'Bow' and HAWSE_START-1.e-7 <= min(z_a,z_b) and max(z_a,z_b) <= HAWSE_END+1.e-7:
            continue
        if z_b < z_a:
            edge_a,edge_b = edge_b,edge_a
        def face(edge, side, kind, rim_width):
            l,r = edge
            depth = min(rim_width, (r[0]-l[0])*.32)
            iw = (l[0]+depth,r[0]-depth)
            x0,x1 = (iw if kind!='rim' else (l[0],iw[0]) if side<0 else (iw[1],r[0]))
            d0,d1 = (0,.1) if kind=='floor' else (.1,.11) if kind=='deck' else (0,.11)
            return [[x,l[1]+d,z] for d in (d0,d1) for x,z in ((x0,l[2]),(x1,r[2]))]
        for kind, name, s in (('floor',FLOOR,0),('deck',DECK,0),('rim',RIM,-1),('rim',RIM,1)):
            verts = np.array(face(edge_b,s,kind,thickness_width) + face(edge_a,s,kind,thickness_width))
            wood = wooden or (stage=='Bow' and max(z_a,z_b) <= HAWSE_START+1.e-8)
            build.add(stage,name,verts,'AA9575' if wood and name==DECK else None,
                      wooden=wood and name==DECK,decorative=name==DECK,standard=True)


def stern_deck(build, edges):
    aperture_forward,aperture_aft=edges[-3,0,2],edges[-2,0,2]
    blunt_at=-136.46
    z=edges[:,0,2]
    j=int(np.searchsorted(-z,-blunt_at))
    weight=(blunt_at-z[j-1])/(z[j]-z[j-1])
    last_wood=edges[j-1]*(1-weight)+edges[j]*weight
    path=np.insert(edges,j,last_wood,axis=0)

    def emit(name, left, right, b, a, height, wooden=False):
        def section(t):
            l,r=left(t),right(t); y,z=t[0,1:]
            return [[x,y+dy,z] for dy in height for x in (l,r)]
        return build.add('Stern',name,section(b)+section(a),'AA9575' if wooden else None,
                         wooden=wooden,decorative=wooden,standard=True)

    port=lambda t:t[0,0]
    starboard=lambda t:t[1,0]
    def rim_width(t):
        return min(float(np.interp(t[0,2],[-124.,-120.],[.36,.40])),(starboard(t)-port(t))*.29)
    port_inner=lambda t:port(t)+rim_width(t)
    starboard_inner=lambda t:starboard(t)-rim_width(t)
    for b,a in zip(path,path[1:]):
        station=(b[0,2]+a[0,2])*.5
        if station<blunt_at:
            # A single closing plate joins the same perimeter band across the stern.
            emit(RIM,port,starboard,b,a,(0,.11))
            continue
        emit(RIM,port,port_inner,b,a,(0,.11))
        emit(RIM,starboard_inner,starboard,b,a,(0,.11))
        panels=[(port_inner,starboard_inner)]
        if aperture_aft<station<aperture_forward:
            # Only the actual chain opening interrupts the planks. Its external rim is continuous.
            panels=[(port_inner,lambda _: -.41),(lambda _: .41,starboard_inner)]
        for left,right in panels:
            emit(FLOOR,left,right,b,a,(0,.10))
            emit(DECK,left,right,b,a,(.10,.11),wooden=True)


def emit_end(build, stage, shape, fore_spans, stern_tube=None):
    direction, join = shape.direction, shape.join
    join_rows = shape.join_rows
    old_y = sorted(join_rows)
    if direction < 0:
        old_y = sorted(set(old_y) | {-5.52,-4.15,-3.94,-3.58,-3.43,-3.06,-2.76,4.95,1.923,2.27})
    else:
        old_y = sorted(set(old_y) | {7.30, 7.8, 4.9})
    rows = []
    for y0 in old_y:
        roof = y0 == old_y[-1]
        cap_y = (shape.deck_y(143.673 if direction>0 else -136.75) - .11) if roof else y0
        z_end = (143.6728 if direction > 0 else min(-136.70,shape.end_at(cap_y))) if roof else shape.end_at(y0)
        z_start = -118.65009 if y0 == -5.52 and direction<0 else join
        if direction > 0:
            base, middle, tip = fore_spans
            z_transition = min(HAWSE_END, z_end - .15)
            zs = np.r_[base[:-1], HAWSE_START + (z_transition-HAWSE_START)*middle[:-1],
                       z_transition + (z_end-z_transition)*tip]
        else:
            reaches = abs(z_end-z_start)
            pivot = z_start - min(12.,reaches*.63)
            zs = np.r_[np.linspace(z_start,pivot,6)[:-1], pivot + (z_end-pivot)*np.array([0,.25,.51,.72,.87,.95,1])]
        row = []
        for j,z in enumerate(zs):
            y = float(shape.deck_y(z)-.11 if roof else y0)
            sides = []
            for side in (-1,1):
                if j==0:
                    if y0 in join_rows:
                        x = join_rows[y0][0 if side<0 else 1]
                        y = y0
                    elif z_start != join:
                        e = ng.mesh(build.by_id['158'])[0]
                        x = e[0 if side<0 else 1,0]
                        z = e[0,2]
                    else:
                        xx = [join_rows[q][0 if side<0 else 1] for q in sorted(join_rows)]
                        x = np.interp(y0,sorted(join_rows),xx)
                elif j==len(zs)-1:
                    half = shape.width(y,z,side,roof)
                    x = side*(np.clip(half,.085,.145) if roof else np.clip(half,.0002,.05))
                else:
                    x = shape.face(y,z,roof,min(1,abs(z-join)/2.3),side)
                sides.append([x,y,z])
            row.append(sides)
        rows.append(np.asarray(row))
    rows = np.asarray(rows)
    # The aft chain pipe cuts a normal opening through the deck and follows a real sloped passage.
    # Retain a shared station just ahead of the local aperture, then divide that last run into solids.
    if stern_tube is not None:
        for k,y in enumerate(old_y):
            if y < 1.923:
                continue
            row=rows[k]
            zz=row[:,0,2].copy()
            z_start=-133.1
            for j,z in enumerate(np.linspace(zz[0],z_start,len(row)-3)[:-1]):
                if j==0:
                    continue
                height=shape.deck_y(z)-.11 if k==len(old_y)-1 else y
                row[j]=[[shape.face(height,z,k==len(old_y)-1,side=s),height,z] for s in (-1,1)]
            end_z=zz[-1]
            span_y=min(y if k!=len(old_y)-1 else 5.61,5.63)
            station=cut(stern_tube,1,span_y+.000005).reshape(-1,3)
            assert len(station),(span_y,y)
            back_z=max(end_z+.018,station[:,2].min()-.02)
            front_z=max(back_z+.025,station[:,2].max()+.02)
            if y<2.0:
                back_z,front_z=end_z+.02,end_z+.12
            for j,z in enumerate((z_start,front_z,back_z),len(row)-4):
                height=shape.deck_y(z)-.11 if k==len(old_y)-1 else y
                row[j]=[[shape.face(height,z,k==len(old_y)-1,side=s),height,z] for s in (-1,1)]
    for k in range(len(rows)-1):
        name, color = level_color(old_y[k],old_y[k+1]); lower,upper = rows[k:k+2]
        for j in range(len(lower)-1):
            if direction>0 and old_y[k]>=HAWSE_BOTTOM and len(fore_spans[0])-1 <= j < len(fore_spans[0])+len(fore_spans[1])-2:
                continue
            a = np.vstack([lower[j],upper[j]]); b = np.vstack([lower[j+1],upper[j+1]])
            if stern_tube is not None and old_y[k]>=1.923 and j==len(lower)-3:
                # Two bearing cheeks leave the through-passage, fitted separately on each side.
                def cheek(section, side):
                    section=section.copy();side_index=0 if side<0 else 1
                    only=section[[side_index,side_index,side_index+2,side_index+2]].copy()
                    for pair in (only[:2],only[2:]):
                        y=pair[0,1]; span_y=min(y if y<5.4 else 5.61,5.63)
                        s=cut(stern_tube,1,span_y+.000005).reshape(-1,3)
                        half=min(abs(pair[0,0])*.96,max(.10,np.max(abs(s[:,0]))+.044))
                        pair[1 if side<0 else 0,0]=half*side
                    return only
                for side in (-1,1):
                    build.add(stage,name,np.vstack([cheek(a,side),cheek(b,side)]),color,standard=True)
                continue
            if stern_tube is not None and old_y[k]>=1.923 and old_y[k]<2.99 and j==len(lower)-2:
                # The source has the six-vertex cap opening here. Leave that last central slit open.
                continue
            build.add(stage,name,np.vstack([b,a] if direction>0 else [a,b]),color,standard=True)
    if stern_tube is None:
        longitudinal_deck(build, stage, rows[-1,:,0,2], rows[-1], .4, direction<0)
    else:
        stern_deck(build, rows[-1])
    return old_y, rows


def profile_hit(poly, center, ray):
    a = poly - center
    b = np.roll(a,-1,axis=0)-a
    det = ray[0]*b[:,1] - ray[1]*b[:,0]
    divisor = np.where(abs(det)>1.e-11,det,np.nan)
    edge = (a[:,0]*ray[1] - a[:,1]*ray[0]) / divisor
    radius = (a[:,0]*b[:,1] - a[:,1]*b[:,0]) / divisor
    valid = (edge>=-1.e-8)&(edge<=1+1.e-8)&(radius>0)
    if not valid.any():
        raise ValueError(f'No radial boundary from {center} along {ray}')
    index = np.argmin(np.where(valid,radius,np.inf))
    return index, float(np.clip(edge[index],0,1))


def ordered_loop(loop, dims):
    d=loop[:,dims]-loop[:,dims].mean(0)
    return loop[np.argsort(np.arctan2(d[:,1],d[:,0]))]


def directions(points, center, projected):
    radial=(points-center) @ np.linalg.inv(projected).T
    return list(np.mod(np.arctan2(radial[:,1],radial[:,0]),2*np.pi))


def resample_profile(points, center, ray, dims):
    i,f = profile_hit(points[:,dims],center,ray)
    return points[i]*(1-f) + points[(i+1)%len(points)]*f


def surface_ring(outer, inner, mid, recess, thickness):
    return [(outer, outer + thickness), (mid, mid + thickness),
            (recess, recess + thickness), (inner, inner + thickness)]


def annulus(build, levels, color, stage='Hawse'):
    for (a,a_back),(b,b_back) in zip(levels,levels[1:]):
        for i in range(len(a)):
            j=(i+1)%len(a)
            q = np.array([[a[i],a[j],b[i],b[j]],[a_back[i],a_back[j],b_back[i],b_back[j]]])
            build.add(stage,ANCHOR,q,color)


def patch_grid(build, x_values, z_values, cavity, surface, thick, color):
    """Horizontal/longitudinal panel edges only, stopping at one small rectangular window."""
    x0,x1,z0,z1=cavity
    for a,b in zip(x_values,x_values[1:]):
        for c,d in zip(z_values,z_values[1:]):
            if x0<=a<b<=x1 and z0<=c<d<=z1:
                continue
            top=np.array([[surface(a,c),surface(a,d)],[surface(b,c),surface(b,d)]])
            build.add('Hawse',ANCHOR,np.array([top,top+thick]),color)
    return np.array([surface(x,z0) for x in x_values if x0<=x<=x1]
           +[surface(x1,z) for z in z_values if z0<z<=z1]
           +[surface(x,z1) for x in x_values[::-1] if x0<=x<x1]
           +[surface(x0,z) for z in z_values[::-1] if z0<z<z1])


def emit_hawse(build, shape, old_y, bow_rows, deck, input_loops):
    side_dim=(1,2); deck_dim=(0,2)
    z_values = bow_rows[-1,:,0,2]
    ii=np.where((z_values>=HAWSE_START-1.e-6)&(z_values<=HAWSE_END+1.e-6))[0]
    cols=bow_rows[:,ii]
    k0=old_y.index(HAWSE_BOTTOM)
    for side,index in ((-1,0),(1,1)):
        outer_side = np.vstack([cols[k0,:,index],cols[k0+1:,-1,index],cols[-1,-2::-1,index],cols[-2:k0:-1,0,index]])
        top_edge=cols[-1,:,index]
        datum=top_edge[:,2]
        st=np.array([-.094*side,0,0]); dt=np.array([0,-.11,0])
        side_box=(4.42,6.32,132.4,135.54)
        deck_box=(1.70,3.66,128.65,133.60)

        def side_point(y,z):
            if y==10:
                return [np.interp(z,datum,top_edge[:,0]),np.interp(z,datum,top_edge[:,1]),z]
            if y==HAWSE_BOTTOM:
                return [np.interp(z,datum,cols[k0,:,index,0]),y,z]
            if abs(z-HAWSE_START)<1.e-7 or abs(z-HAWSE_END)<1.e-7:
                edge=cols[k0:,0 if z<130 else -1,index]
                return [np.interp(y,edge[:,1],edge[:,0]),y,z]
            world_x=shape.face(y,z,side=side)
            if 6.0<y<6.66 and 132.42<z<134.65:
                # The source rim curves past the upper shoulder of the pipe.
                # Keep the back of this patch out of the drainage/chain envelope.
                world_x=side*max(world_x*side,2.76)
            return [world_x,y,z]

        def deck_point(f,z):
            half=abs(np.interp(z,datum,top_edge[:,0]))
            x=side*(half if f==6 else min(f,half-.075))
            return [x,np.interp(z,datum,top_edge[:,1])+.11,z]

        sy=np.unique(np.r_[old_y[k0:-1],side_box[:2],10.])
        sz=np.unique(np.r_[datum,side_box[2:]])
        dz=np.unique(np.r_[datum,deck_box[2:]])
        side_window=patch_grid(build,sy,sz,side_box,side_point,st,'6F7275')
        deck_window=patch_grid(build,np.array([0,*deck_box[:2],6.]),dz,deck_box,deck_point,dt,'636A6C')
        side_loop=next(x for x in input_loops if len(x)==8 and x[:,0].mean()*side>0)
        deck_loop=next(x for x in input_loops if len(x)==21 and x[:,0].mean()*side>0).copy()
        deck_loop[:,1]=shape.deck_y(deck_loop[:,2])
        side_loop=ordered_loop(side_loop,side_dim); deck_loop=ordered_loop(deck_loop,deck_dim)
        a,b=side_loop.mean(0),deck_loop.mean(0)
        axis=b-a; axis/=np.linalg.norm(axis)
        u=np.cross(axis,[1,0,0]);u/=np.linalg.norm(u); w=np.cross(axis,u)
        ui=np.stack([u,w],axis=1)
        proj_side=ui[list(side_dim)]; proj_deck=ui[list(deck_dim)]
        # An edge can meet several coplanar subdivisions without creating a gap. Use the
        # needed directions locally and share actual line segments with the adjacent part.
        side_angles=directions(side_loop[:,side_dim],a[list(side_dim)],proj_side)
        deck_angles=directions(deck_loop[:,deck_dim],b[list(deck_dim)],proj_deck)

        def vectors(angles):
            radians=np.unique(np.round(angles,6))
            return np.c_[np.cos(radians),np.sin(radians)]

        def rings(profiles,center,dims,proj,angles):
            rays=vectors(angles) @ proj.T
            return [np.array([resample_profile(p,center[list(dims)],ray,dims) for ray in rays]) for p in profiles]

        side_ring=rings((side_window,side_loop),a,side_dim,proj_side,
                        side_angles+directions(side_window[:,side_dim],a[list(side_dim)],proj_side))
        deck_ring=rings((deck_window,deck_loop),b,deck_dim,proj_deck,
                        deck_angles+directions(deck_window[:,deck_dim],b[list(deck_dim)],proj_deck))
        so,si=side_ring; do,di=deck_ring
        annulus(build,[(so,so+st),(si,si+st)],'6F7275')
        annulus(build,[(do,do+dt),(di,di+dt)],'636A6C')
        side_uv=(side_loop-a) @ ui
        deck_uv=(deck_loop-b) @ ui
        bore_rays=vectors(np.mod(np.arctan2(*np.vstack([side_uv,deck_uv])[:,::-1].T),2*np.pi))

        def bore_profile(profile, uv):
            points=[]
            for ray in bore_rays:
                i,weight=profile_hit(uv,np.zeros(2),ray)
                points.append(profile[i]*(1-weight)+profile[(i+1)%len(profile)]*weight)
            return np.array(points)

        inner_a=bore_profile(side_loop,side_uv)+st
        inner_b=bore_profile(deck_loop,deck_uv)+dt
        radial=bore_rays @ ui.T
        # Thick tube wall, expanded in the common transverse plane between the two source rims.
        annulus(build,[(inner_a,inner_a+radial*.135),(inner_b,inner_b+radial*.135)],'4F5150')
        build.audit[f'hawse_{side}']=dict(side_opening=si.tolist(),deck_opening=di.tolist(),
                                       side_back=inner_a.tolist(),deck_back=inner_b.tolist(),
                                       boundary=outer_side.tolist(),centerline=[a.tolist(),b.tolist()])


def unit(v):
    return v / np.linalg.norm(v)


def frame_axis(y, x):
    y = unit(y)
    z = unit(np.cross(x,y))
    return np.stack([np.cross(y,z),y,z],axis=1)


def fit_stock(build, stage, group, part_id, triangle, frame, color, catalog):
    v=np.unique(triangle.reshape(-1,3),axis=0)
    local=v @ frame
    center=(local.min(0)+local.max(0))*.5
    box=catalog[part_id]
    low=np.array([float(box[f'{c}最小_m']) for c in 'XYZ'])
    high=np.array([float(box[f'{c}最大_m']) for c in 'XYZ'])
    scale=np.ptp(local,axis=0)/(high-low)
    e=build.add_stock(stage,group,part_id,(center-(high+low)*.5*scale) @ frame.T,frame,scale,color)
    return e


def fittings(build, vertices, objects, stern, bow_edge, stern_edge):
    with (PROJECT/'Navalart_Stock_Construction_Parts.csv').open(encoding='utf-8-sig') as stream:
        catalog={int(x['原版ID']):x for x in csv.DictReader(stream)}
    by_name={k:vertices[faces] for (k,_),faces in objects.items() if k.startswith(('gm969','gm970'))}
    for stage,shank,head in (('Hawse','gm969_21_0','gm970_23_0'),('Hawse','gm969_22_0','gm970_24_0'),
                             ('Stern','gm969_58_0','gm970_59_0')):
        stem, crown=by_name[shank],by_name[head]
        s=np.unique(stem.reshape(-1,3),axis=0); c=np.unique(crown.reshape(-1,3),axis=0)
        _,_,sv=np.linalg.svd(s-s.mean(0),full_matrices=False)
        _,_,cv=np.linalg.svd(c-c.mean(0),full_matrices=False)
        y=sv[0]*np.sign(sv[0,1]); x=cv[np.argmin(abs(cv@y))]
        # Anchor arms stay outward of the sloped chain route on each side.
        common=frame_axis(y,x)
        fit_stock(build,stage,ANCHOR,1194,stem,common,'373735',catalog)
        fit_stock(build,stage,ANCHOR,894,crown,common,'373735',catalog)
    def deck_contact(z, edge):
        i=np.argsort(edge[:,0,2]); e=edge[i,0]
        return np.interp(z,e[:,2],e[:,1])+.11

    def chain(stage, guide, thickness):
        for a,b in zip(guide,guide[1:]):
            vector=b-a; length=np.linalg.norm(vector); z=unit(vector); x=unit(np.cross([0,1,0],z))
            frame=np.stack([x,np.cross(z,x),z],axis=1)
            build.add_stock(stage,ANCHOR,228,(a+b)*.5,frame,[thickness,thickness,length/1.460004],'3D3C38')

    for side in (-1,1):
        # The source chain mesh on deck is split into small linked components. The visibly
        # offset fittings at Z=130 identify the two runs and their different X coordinates.
        z=np.array([121.8,123.16,124.54,125.91,127.27,128.63,129.95,131.23])
        x=side*np.interp(z,[121.8,128.0,130.19,131.23],[2.63,2.63,2.67 if side<0 else 2.7765,2.68])
        y=deck_contact(z,bow_edge)+.117
        guide=np.stack([x,y,z],axis=1)
        chain('Hawse',guide,.9)
    z=np.linspace(-135.075,-129.125,6)
    chain('Stern',np.stack([np.zeros(len(z)),deck_contact(z,stern_edge)+.1015,z],axis=1),.78)
    for i in (18,19):
        tri=stern[i]
        top=tri[:,:,1].max()-.018; bottom=tri[:,:,1].min()+.018
        ys=bottom+(top-bottom)*np.array([0,.075,.23,.72,.90,1])
        rings=[]
        for y in ys:
            s=cut(tri,1,y); lo=s[:,:,2].min(); hi=s[:,:,2].max()
            z_values=lo+(hi-lo)*np.array([.003,.33,.997]); ring=[]
            for z, xs in zip(z_values,crossings(s,2,z_values,0)):
                x0,x1=min(xs),max(xs)
                if x1-x0<.016:
                    cx=(x0+x1)*.5; x0,x1=cx-.008,cx+.008
                ring.append([[x0,y,z],[x1,y,z]])
            rings.append(ring)
        for a,b in zip(rings,rings[1:]):
            for j in range(2):
                build.add('Stern',SHAFTS,[a[j+1],b[j+1],a[j],b[j]],'6E5041',standard=True)


def stern_liner(build, tube):
    loops=sorted((p for p in boundaries(tube) if len(p)==16),key=lambda p:p[:,1].mean())
    a,b=[p.mean(0) for p in loops]
    tangent=unit(b-a); u=np.array([1.,0,0]); w=unit(np.cross(tangent,u)); frame=np.stack([u,w],axis=1)
    angles=np.linspace(0,2*np.pi,16,endpoint=False); rays=np.c_[np.cos(angles),np.sin(angles)]
    rings=[]
    for loop,c, inset in zip(loops,(a,b),(.055,-.195)):
        uv=(loop-c) @ frame
        order=np.argsort(np.arctan2(uv[:,1],uv[:,0])); uv,loop=uv[order],loop[order]
        pp=[]
        for ray in rays:
            i,s=profile_hit(uv,np.zeros(2),ray)
            pp.append(loop[i]*(1-s)+loop[(i+1)%len(loop)]*s)
        pp=np.array(pp)+tangent*inset
        rings.append((pp,pp+(rays @ frame.T)*.065))
    start=build.instance
    annulus(build,rings,'4F5150','Stern')
    build.audit['hawse_stern']=dict(side_back=rings[0][0].tolist(),deck_back=rings[1][0].tolist(),
                                  centerline=[a.tolist(),b.tolist()],ids=list(map(str,range(start,build.instance))))


def stem_breakwater(build, shape):
    stations=np.array([141.50,141.68,142.,142.35,142.65,143.,143.28,143.50,143.648])
    for side in (-1,1):
        ends=[]
        for z in stations:
            cloud=cut(shape.t,2,z).reshape(-1,3)
            cloud=cloud[(cloud[:,0]*side>.008)&(cloud[:,1]>9.11)]
            top=cloud[np.argmax(cloud[:,1])]
            x=top[0]; y_floor=shape.deck_y(z)-.012
            w=min(.070,abs(x)*.34)
            ends.append([[x-w,y_floor,z],[x+w,y_floor,z],[x-w,top[1],z],[x+w,top[1],z]])
        for a,b in zip(ends,ends[1:]):
            build.add('Bow',RIM,b+a,'6F7275',standard=True)


def main():
    v,obj,groups=source_arrays()
    build=Build();build.remove_ends()
    bow,stern=groups['bow_1_0'][0],groups['stern_25_0'][0]
    deck=next(v[f] for (k,_),f in obj.items() if k.endswith('bow_1_1'))
    start=compatible_join(build,J_BOW,1); start[-9.519]=start.get(-9.519,(-.51,.51))
    nose=EndShape(bow,deck,1,J_BOW,start,max(start)+.11)
    aft_start=compatible_join(build,J_AFT,-1)
    tail=EndShape(stern,None,-1,J_AFT,aft_start,max(aft_start)+.11)
    f_spans=(np.array([J_BOW,124.5,126.5,HAWSE_START]),np.linspace(0,1,7),
             np.array([0,.18,.34,.50,.66,.79,.89,.96,1]))
    old_y, bow_rows = emit_end(build,'Bow',nose,f_spans)
    aft_y,aft_rows=emit_end(build,'Stern',tail,None,groups['stern_25_0'][1])
    stem_breakwater(build,nose)
    emit_hawse(build,nose,old_y,bow_rows,deck,boundaries(bow))
    stern_liner(build,groups['stern_25_0'][1])
    fittings(build,v,obj,groups['stern_25_0'],bow_rows[-1],aft_rows[-1])
    print('Old replaced and new parts',[(k,len(build.removed[k]),len(v)) for k,v in build.new.items()])
    print('Bow',build.export('Schlieffen_V4_Bow.na',['Bow','Hawse']))
    print('Stern',build.export('Schlieffen_V4_Stern.na',['Stern']))
    print('Hull',build.export('Schlieffen_V4_Hull.na',['Bow','Hawse','Stern'],shell_only=True))
    print('Final',build.export('施里芬_船体阶段1_V4.na',['Bow','Hawse','Stern']))
    np.savez_compressed(WORK/'Stations.npz',bow=bow_rows,stern=aft_rows,source_bow=bow,source_stern=stern)
    (WORK/'Build.json').write_text(json.dumps(dict(audit=build.audit,removed={k:sorted(v,key=int) for k,v in build.removed.items()},
         added={s:[(g,e.get('instanceId')) for g,e in vv] for s,vv in build.new.items()}, source_scale=15),ensure_ascii=False),encoding='utf8')
    return build


if __name__=='__main__':
    main()
