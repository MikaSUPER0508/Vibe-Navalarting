import argparse
from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from assemble import digest, load_obj, triangles
from survey import connected_faces, section

sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import F, make_round_hull, make_vertex_hull, mesh, volume

TOP = '2A2E31'
LOWER = '25292C'
SAIL = '292D30'
FOIL = '282C2F'
SHROUD = '2B2D2E'
LIMIT = 2800


def cross(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def ray_distances(segments, directions, center):
    a = segments[:, 0] - center
    edge = segments[:, 1] - segments[:, 0]
    den = cross(directions[:, None], edge[None])
    with np.errstate(invalid='ignore', divide='ignore'):
        along = cross(a, edge)[None] / den
        u = cross(a[None], directions[:, None]) / den
    hit = (u >= -1e-8) & (u <= 1 + 1e-8) & (along > 0) & np.isfinite(along)
    return np.where(hit, along, -np.inf).max(1)


class RadialBody:
    def __init__(self, tris, count, mode):
        self.tris = tris
        self.min = tris[:, :, 2].min(1)
        self.max = tris[:, :, 2].max(1)
        self.lo, self.hi = self.min.min(), self.max.max()
        self.mode = mode
        self.angles = np.arange(count) * (2 * np.pi / count)
        self.mirror = (count // 2 - np.arange(count)) % count

    def section(self, z):
        cut = self.tris[(self.min < z) & (self.max >= z)]
        return section(cut, 2, z, [0, 1])

    @lru_cache(None)
    def raw(self, z):
        seg = self.section(z)
        points = seg.reshape(-1, 2)
        lo, hi = points.min(0), points.max(0)
        center = np.array([0, (hi[1] + lo[1]) / 2])
        angles = self.angles
        directions = np.stack([np.cos(angles), np.sin(angles)], 1)
        aspect = np.array([max(abs(lo[0]), abs(hi[0])), (hi[1] - lo[1]) / 2])
        rays = directions * aspect
        rays /= np.linalg.norm(rays, axis=1)[:, None]
        radius = ray_distances(seg, rays, center)
        radius = np.maximum(radius, radius[self.mirror])
        good = np.isfinite(radius)
        if not good.all():
            if good.sum() < len(radius) * .65:
                raise ValueError(f'{self.mode} section has too few radial intersections at {z}')
            radius[~good] = np.interp(angles[~good], angles[good], radius[good], period=2*np.pi)
        xy = center + rays * radius[:, None]
        xy[[len(xy)//4, 3*len(xy)//4], 0] = 0.
        return xy, center

    @lru_cache(None)
    def ring(self, z):
        ring, center = self.raw(z)
        if self.mode == 'hull' and -13.0 < z < 16.4:
            # This barrel has a constant top profile. Bridge the modelled
            # recesses from the matching undisturbed sections at either end.
            a, b = -13.0, 16.4
            low, center = self.raw(a)
            high, _ = self.raw(b)
            w = (z-a)/(b-a)
            ring = (1-w)*low + w*high
        if self.mode == 'hull':
            ring = ring.copy()
            for a, b, first, last in [(-53, -48, 5, 7), (50, 52, 5, 7),
                                      (65.9, 67.3, 6, 8), (68, 71.8, 0, 1)]:
                if a < z < b:
                    affected = np.arange(first, last+1)
                    idx = np.unique(np.r_[affected, self.mirror[affected]])
                    w = (z-a)/(b-a)
                    ring[idx] = (1-w)*self.raw(a)[0][idx] + w*self.raw(b)[0][idx]
        if self.mode == 'sail':
            ring = ring.copy()
            n = len(ring)//4
            for a, b in [(27.05, 27.84), (32.13, 33.89), (34.85, 36.87), (37.89, 38.39)]:
                if a < z < b:
                    w = (z-a)/(b-a)
                    sl = slice(n-1, n+2)
                    ring[sl] = (1-w)*self.raw(a)[0][sl] + w*self.raw(b)[0][sl]
        return np.c_[ring, np.full(len(ring), z)], np.r_[center, z]

    def select(self, start, end, anchors, max_stations, target, pitch, min_step):
        seed = np.array([start, *anchors, end])
        dense = np.unique(np.r_[np.arange(start, end, pitch), seed])
        rings = np.array([self.ring(float(z))[0][:, :2] for z in dense])
        selected = list(np.searchsorted(dense, seed))
        error_max = 0.
        while True:
            worst = (-1, 0)
            error_max = 0.
            for i, j in zip(selected, selected[1:]):
                z = dense[i + 1:j]
                if not len(z):
                    continue
                weight = ((z-dense[i])/(dense[j]-dense[i]))[:, None, None]
                estimate = rings[i] + weight*(rings[j]-rings[i])
                err = np.linalg.norm(estimate-rings[i+1:j], axis=2).max(1)
                error_max = max(error_max, float(err.max()))
                allowed = (z-dense[i] >= min_step) & (dense[j]-z >= min_step)
                candidate = np.where(allowed, err, -1)
                k = int(candidate.argmax())
                worst = max(worst, (float(candidate[k]), i + 1 + k))
            if len(selected) >= max_stations or worst[0] <= target:
                break
            selected.append(worst[1])
            selected.sort()
        return dense[selected], error_max


class Build:
    def __init__(self):
        self.root = ET.Element('root')
        self.ship = ET.SubElement(
            self.root, 'ship', author='',
            description='955A | native exterior hull | 68.81x OBJ | V1',
            alwaysgeneratenewthumbnail='True', hornType='1', hornPitch='1', tracerCol='E53D4FFF')
        self.groups = defaultdict(list)
        self.planned = []

    def append(self, group, part, vertices):
        self.ship.append(part)
        self.groups[group].append(len(self.planned) + 1)
        self.planned.append(vertices)

    def part(self, group, fore, aft, color):
        v = np.r_[fore, aft]
        if volume(v, F) < 0:
            v = v[[1, 0, 3, 2, 5, 4, 7, 6]]
        iid = len(self.planned) + 1
        try:
            part = make_vertex_hull(iid, v, color, gloss=.12, armor=10, decimals=7)
        except ValueError as exc:
            raise ValueError(f'{group} item {iid}, {v.round(6).tolist()}') from exc
        self.append(group, part, v)

    def round_part(self, group, a, ra, b, rb, color):
        part = make_round_hull(len(self.planned)+1, a, ra, b, rb,
                               color, gloss=.12, armor=10, decimals=7)
        self.append(group, part, np.full((8, 3), np.nan))

    def radial(self, group, source, zs, thickness, color, close=()):
        rings = []
        for z in zs:
            out, mid = source.ring(float(z))
            diff = out - mid
            rad = np.linalg.norm(diff, axis=1)
            inner = out - diff * np.minimum(thickness / rad, .45)[:, None]
            if source.mode == 'sail' or source.mode == 'hull' and z > 85.12:
                # A convex inner rim gives the tightly rounded tips a sound
                # closure even where the outside meets a sharp source corner.
                radii = np.ptp(out[:, :2], axis=0)/2
                circle = np.c_[np.cos(source.angles), np.sin(source.angles)]
                fraction = .72*np.linalg.norm(diff[:, :2]/radii, axis=1).min()
                inner[:, :2] = mid[:2] + circle*radii*fraction
            rings.append((out, inner, mid))
        for idx, (aft, fore) in enumerate(zip(rings, rings[1:])):
            r, ri, rc = aft
            f, fi, fc = fore
            for j in range(len(r)):
                k = (j + 1) % len(r)
                tint = color if isinstance(color, str) else color(r[j], r[k], f[j], f[k])
                self.part(group, [f[j], f[k], fi[j], fi[k]], [r[j], r[k], ri[j], ri[k]], tint)
            if idx in close:
                for j in range(0, len(r), 2):
                    k, m = (j+1) % len(r), (j+2) % len(r)
                    tint = color if isinstance(color, str) else color(r[j], r[k], f[j], f[k])
                    self.part(group, [fi[j], fi[k], fc, fi[m]], [ri[j], ri[k], rc, ri[m]], tint)

    def foil(self, group, tris, axis, count, chords, color=FOIL):
        span = tris[..., axis]
        lo, hi = span.min(), span.max()
        ortho = 1-axis
        # Cosine spacing resolves rounded tips without closely spaced central panels.
        ts = (1-np.cos(np.linspace(0, np.pi, count)))/2
        rings = []
        pad = min(.010, (hi-lo)*.006)
        for local in lo+ts*(hi-lo):
            query = np.clip(local, lo+pad, hi-pad)
            segments = section(tris, axis, query, [2, ortho])
            coords = segments.reshape(-1, 2)
            zlo, zhi = coords[:, 0].min(), coords[:, 0].max()
            ring = np.empty((len(chords), 2, 3))
            ring[:, :, axis] = local
            for i, z in enumerate(zlo+np.asarray(chords)*(zhi-zlo)):
                z_probe = np.clip(z, zlo+1e-5, zhi-1e-5)
                av, bv = segments[:, 0], segments[:, 1]
                hits = (av[:, 0] < z_probe) != (bv[:, 0] < z_probe)
                a, b = av[hits], bv[hits]
                t = (z_probe-a[:, 0])/(b[:, 0]-a[:, 0])
                y = a[:, 1]+t*(b[:, 1]-a[:, 1])
                if not len(y):
                    y = np.array([coords[np.argmin(abs(coords[:, 0]-z)), 1]])
                center = (y.max()+y.min())/2
                radius = max(.0015, (y.max()-y.min())/2)
                ring[i, :, 2] = z
                ring[i, :, ortho] = [center-radius, center+radius]
            rings.append(ring)
        for a, b in zip(rings, rings[1:]):
            for j in range(len(chords)-1):
                self.part(group, [*a[j+1], *b[j+1]], [*a[j], *b[j]], color)

    def write(self, path):
        if len(self.planned) > LIMIT:
            raise ValueError(f'{len(self.planned)} parts over limit {LIMIT}')
        groups = ET.SubElement(self.ship, 'partGroups')
        for number, (name, ids) in enumerate(self.groups.items()):
            ET.SubElement(groups, 'group', name=name, hotkey=str(number),
                          primary=str(ids[0]), ids=','.join(map(str, ids)))
        ET.indent(self.root, space='  ')
        ET.ElementTree(self.root).write(path, encoding='utf-8', xml_declaration=True)


def tint(*pts):
    return LOWER if np.array(pts)[:, 1].mean() < 0 else TOP


def construct(source, path):
    vertices, _, _, objects = load_obj(source)

    @lru_cache(None)
    def object_faces(name):
        return triangles(objects[name][2])[:, :, 0] - 1

    @lru_cache(None)
    def components(name):
        faces = object_faces(name)
        return [vertices[faces[index]] for index in connected_faces(vertices, faces)]

    def whole(name):
        return vertices[object_faces(name)]

    ship = Build()
    covers = ['Fwd_Door_Port', 'Fwd_Door_Starboard'] + [f'Tube_{i}' for i in range(1, 7)]
    body = RadialBody(np.concatenate([components('Hull')[0], *(whole(n) for n in covers)]),
                      48, 'hull')
    z, fit = body.select(body.lo+.0002, body.hi-.0002,
                         [-13, 16.4, 64, 67.97, 71.63, 84.90, 85.1, 85.13],
                         38, .055, .22, .15)
    ship.radial('Main hull', body, z, .31, tint, close=(0, len(z)-2))

    sail = RadialBody(components('Sail_Surfaced')[0], 24, 'sail')
    zs, sail_fit = sail.select(sail.lo+.014, sail.hi-.003,
                               [24.078, 24.182, 27.2, 39.2, 44.86, 44.98, 45.20, 45.48],
                               18, .11, .12, .075)
    ship.radial('Sail', sail, zs, .16, SAIL, close=(0, len(zs)-2))

    rudder_chords = [0, .06, .18, .38, .61, .81, .95, 1]
    wing_chords = [0, .08, .25, .52, .76, .93, 1]
    for side in ('Lower', 'Upper'):
        ship.foil('Vertical rudders', whole('Rudder_' + side), 1, 7, rudder_chords)
    for side, i in [('Port', 6), ('Starboard', 7)]:
        ship.foil('Stern planes', components('Hull')[i], 0, 7, wing_chords)
        ship.foil('Stern planes', whole('Stern_Plane_' + side), 0, 6, wing_chords)
    for i in (8, 9):
        ship.foil('Stern tips', components('Hull')[i], 1, 6, wing_chords)
    for i in (4, 5):
        ship.foil('Stern tips', components('Hull')[i], 0, 4, [0, .22, .73, 1])

    shroud = RadialBody(components('Hull')[1], 32, 'shroud')
    # The outer housing is a hollow ring. Its inner rim is left open aft.
    zn = np.array([shroud.lo+.001, -84.13, -83.73, -82.88, -81.69, -80.40, -79.58, shroud.hi-.0005])
    ship.radial('Stern shroud', shroud, zn, .27, SHROUD)
    hub = RadialBody(components('Propeller')[0], 24, 'hub')
    hub_stations = [hub.lo+.001, -84.80, -84.30, -83.75, -83.10, -82.25,
                    -81.20, hub.hi-.0005]
    for a, b in zip(hub_stations, hub_stations[1:]):
        ri, center_i = hub.ring(a)
        rj, center_j = hub.ring(b)
        ra = np.linalg.norm(ri-center_i, axis=1).mean()
        rb = np.linalg.norm(rj-center_j, axis=1).mean()
        ship.round_part('Stern hub', center_i, ra, center_j, rb, '716454' if b < -83.75 else SHROUD)

    for piece in [components('Sail_Surfaced')[1], components('Sail_Surfaced')[3], whole('Flagpost')]:
        minimum, maximum = piece.min(axis=(0, 1)), piece.max(axis=(0, 1))
        x, _, mast_z = (maximum+minimum)/2
        radius = (maximum[[0, 2]]-minimum[[0, 2]]).mean()/2
        start = min(minimum[1], 11.64)
        top = maximum[1]
        mast_color = '353A3E'
        ship.round_part('Masts', [x, start, mast_z], radius,
                        [x, top-.22*(top-start), mast_z], radius, mast_color)
        ship.round_part('Masts', [x, top-.22*(top-start), mast_z], radius,
                        [x, top, mast_z], .45*radius, mast_color)
    ship.write(path)
    build = {
        'source_sha256': digest(source),
        'candidate_sha256': digest(path),
        'groups': ship.groups,
        'hull_z_m': z.tolist(),
        'sail_z_m': zs.tolist(),
        'shroud_z_m': zn.tolist(),
        'hull_centerline_ray_interpolation_max_m': fit,
        'sail_centerline_ray_interpolation_max_m': sail_fit,
    }
    np.savez(path.with_name('BuildVertices.npz'), vertices=np.array(ship.planned))
    path.with_name('Build.json').write_text(json.dumps(build, indent=2), encoding='utf-8')
    print({name: len(ids) for name, ids in ship.groups.items()}, 'total', len(ship.planned))
    print(f'hull stations {len(z)}, sail stations {len(zs)}, sampling errors {fit:.4f}, {sail_fit:.4f} m')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    construct(args.source, args.output)
