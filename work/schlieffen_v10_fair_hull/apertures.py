from dataclasses import dataclass

import numpy as np

from edit import REFLECT, SHELL, STEEL, TIMBER, unit
from inspect_inputs import FLOOR, HAWSE, RIM, source
from anchor_probe import boundaries
from loft import perimeter, plate_inward

LINER = "485156"
SEAT = "646B70"
BOW_RECESS = np.array([
    [5.88, 132.61], [6.43, 132.55], [6.93, 132.92], [7.43, 133.43],
    [7.59, 134.04], [7.43, 134.71], [7.52, 135.22], [7.54, 135.61],
    [7.10, 135.74], [6.44, 135.66], [5.65, 135.28], [5.05, 134.81],
    [4.57, 134.20], [4.53, 133.70], [4.86, 133.25], [5.37, 132.89],
])


def cross2(a, b):
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def sorted_profile(points, dims):
    center = points[:, dims].mean(0)
    x, y = (points[:, dims] - center).T
    return points[np.argsort(np.arctan2(y, x))]


def projected_rim(profile, dims, center, directions):
    """Resample a source perimeter along rays that meet real outer grid nodes."""
    coords = profile[:, dims]
    delta = np.roll(coords, -1, axis=0) - coords
    spatial = np.roll(profile, -1, axis=0) - profile
    points = []
    for d in directions:
        denominator = cross2(np.broadcast_to(d, delta.shape), delta)
        valid = abs(denominator) > 1.e-9
        t = np.divide(cross2(coords - center, delta), denominator,
                      where=valid, out=np.zeros(len(coords)))
        k = np.divide(cross2(coords - center, d), denominator,
                      where=valid, out=np.zeros(len(coords)))
        valid &= (t > 1.e-8) & (k >= -1.e-7) & (k <= 1. + 1.e-7)
        if not valid.any():
            raise ValueError(("opening profile has no intersection", center.tolist(), d.tolist()))
        j = np.argmin(np.where(valid, t, np.inf))
        points.append(profile[j] + k[j] * spatial[j])
    return np.asarray(points)


def transition(edit, outside, inside, back, color, role, armor=20, wooden=False, group=HAWSE):
    """A dressed perimeter uses one closed eight-vertex plate per sector."""
    ids = []
    for j in range(len(outside)):
        k = (j + 1) % len(outside)
        q = np.array([outside[j], outside[k], inside[k], inside[j]])
        ids.append(edit.slab(group, q, back(q), color, role=role, armor=armor, wooden=wooden))
    return ids


@dataclass
class Opening:
    label: str
    outside: np.ndarray
    throat: np.ndarray
    source_lower: np.ndarray
    source_exit: np.ndarray
    port: bool = False


def shell_openings(edit, end, outside):
    data = source()
    if end.bow:
        lower = [q for q in boundaries(data["bow_1_0.0"]) if len(q) == 8 and q[:, 0].mean() > 0][0]
        upper = [q for q in boundaries(data["bow_1_1.0"]) if len(q) == 5 and q[:, 0].mean() > 0][0]
        aperture = []
        for n, side in enumerate((1., -1.)):
            surface = outside[n] * [side, 1., 1.]
            center = lower[:, 1:].mean(0)
            direction = surface[:, 1:] - center
            sill_profile = np.c_[np.zeros(len(BOW_RECESS)), BOW_RECESS]
            sill = projected_rim(sill_profile, (1, 2), center, direction)
            rim = projected_rim(sorted_profile(lower, (1, 2)), (1, 2), center, direction)
            lengths = np.linalg.norm(direction, axis=1)
            sr = np.linalg.norm(sill[:, 1:] - center, axis=1)
            rr = np.linalg.norm(rim[:, 1:] - center, axis=1)
            sill[:, 1:] = center + direction * (np.maximum(sr, rr + .15)/lengths)[:, None]
            # The clean side envelope is interpolated from the two unchanged
            # shell stations bordering the recess.
            z0, z1 = surface[:, 2].min(), surface[:, 2].max()
            a = surface[surface[:, 2] == z0]
            b = surface[surface[:, 2] == z1]
            a, b = a[np.argsort(a[:, 1])], b[np.argsort(b[:, 1])]
            y0, y1 = surface[:, 1].min(), surface[:, 1].max()
            low = surface[surface[:, 1] == y0]
            high = surface[surface[:, 1] == y1]
            low, high = low[np.argsort(low[:, 2])], high[np.argsort(high[:, 2])]

            def flank(q):
                t = (q[:, 2] - z0) / (z1 - z0)
                u = (q[:, 1] - y0) / (y1 - y0)
                longitudinal = (1.-t)*np.interp(q[:, 1], a[:, 1], a[:, 0]) + t*np.interp(q[:, 1], b[:, 1], b[:, 0])
                low_bend = np.interp(q[:, 2], low[:, 2], low[:, 0]) - (1.-t)*low[0, 0] - t*low[-1, 0]
                high_bend = np.interp(q[:, 2], high[:, 2], high[:, 0]) - (1.-t)*high[0, 0] - t*high[-1, 0]
                return longitudinal + (1.-u)*low_bend + u*high_bend

            sill[:, 0] = flank(sill)
            rim[:, 0] = np.minimum(rim[:, 0], flank(rim) - .135)
            # Keep the seat and throat on the source coordinates. A single
            # shared bevel carries the broad indentation into the liner.
            mid = sill * .57 + rim * .43
            mid[:, 0] -= .024
            mirror = np.array([side, 1., 1.])
            rim, sill, mid = rim * mirror, sill * mirror, mid * mirror
            label = "艏右舷" if side > 0 else "艏左舷"
            back = lambda q: plate_inward(q, side, .11)
            transition(edit, outside[n], sill, back, SHELL, label + "锚穴外缘", armor=0)
            transition(edit, sill, mid, back, SHELL, label + "锚穴斜壁")
            transition(edit, mid, rim, back, SEAT, label + "锚穴槽底")
            aperture.append(Opening(label, outside[n], rim, lower * mirror, upper * mirror, side < 0))
        return aperture

    turns = boundaries(data["stern_25_0.1"])
    lower = next(q for q in turns if len(q) == 16 and q[:, 1].mean() < 3.)
    upper = next(q for q in boundaries(data["stern_25_1.0"]) if len(q) == 6)
    center = lower.mean(0)
    angles = outside[0][:, :2] - center[:2]
    lip = projected_rim(sorted_profile(lower, (0, 1)), (0, 1), center[:2], angles)
    for i, (x, y, z) in enumerate(lip):
        lip[i, 2] = .92*end.opening_skin(x, y) + .08*z - .018
    throat = lip * .85 + lip.mean(0) * .15 + [0, .012, .080]
    back = lambda q: q + [0., 0., .098]
    transition(edit, outside[0], lip, back, SHELL, "艉锚口外板", armor=0)
    transition(edit, lip, throat, back, SEAT, "艉锚口斜壁")
    return [Opening("艉中线", outside[0], throat, lower, upper)]


class Deck:
    def __init__(self, end):
        self.end = end
        d = end.sole()
        self.coord = d[np.argsort(d[:, 2])]
        self.bounds = (128.45, 133.68) if end.bow else (-136.265, -134.685)
        self.nodes = np.unique(np.r_[self.coord[:, 2], self.bounds])
        self.patch = self.nodes[(self.nodes >= self.bounds[0]) & (self.nodes <= self.bounds[1])]

    def outer(self, z):
        x, y = [np.interp(z, self.coord[:, 2], self.coord[:, t]) for t in range(2)]
        return np.array([x, y, z])

    def inner(self, z):
        x, y, _ = self.outer(z)
        return np.array([x - min(.40, x * .55), y, z])

    def roof(self, z):
        return np.interp(z, self.coord[:, 2], self.coord[:, 1])

    def build(self, edit, apertures):
        openings = []
        label = self.end.role
        down = np.array([0., -.11, 0.])
        for z0, z1 in zip(self.nodes, self.nodes[1:]):
            a, b = self.inner(z0), self.inner(z1)
            for side in (1., -1.):
                q = np.array([a, b, self.outer(z1), self.outer(z0)]) * [side, 1., 1.]
                edit.slab(RIM, q, q + down, SHELL, role=label + "齐平勾边", armor=5)
            if self.bounds[0] <= z0 and z1 <= self.bounds[1]:
                continue
            wooden = (z0 != self.nodes[0] or a[0] > .045) if not self.end.bow else z1 <= self.bounds[0]
            q = np.array([a, a*REFLECT, b*REFLECT, b])
            paint = TIMBER if wooden else STEEL if self.end.bow else SHELL
            edit.slab(FLOOR, q, q + down, paint, role=label + "甲板",
                      armor=5, wooden=wooden)
        for hole in apertures:
            count = len(hole.throat)
            slices = len(self.patch) - 1
            transverse = count//2 - slices
            if transverse < 1:
                raise ValueError(("deck opening needs more sides", hole.label, slices, count))
            scale = np.linspace(0., 1., transverse + 1) if self.end.bow else np.linspace(-1., 1., transverse + 1)
            side = -1. if hole.port else 1.
            grid = np.array([self.inner(z) * [i * side, 1., 1.] for z in self.patch for i in scale])
            loop = perimeter(grid.reshape(len(self.patch), len(scale), 3))
            src = sorted_profile(hole.source_exit, (0, 2))
            center = src[:, (0, 2)].mean(0)
            if self.end.bow:
                profiles = boundaries(source()["bow_1_0.0"])
                target_side = -1. if hole.port else 1.
                cover = next(loop for loop in profiles if len(loop) == 21 and loop[:, 0].mean()*target_side > 0.)
                cover = sorted_profile(cover, (0, 2))
                for dimension in (0, 2):
                    lo, hi = src[:, dimension].min(), src[:, dimension].max()
                    scaled = (cover[:, dimension] - cover[:, dimension].min()) / np.ptp(cover[:, dimension])
                    cover[:, dimension] = lo + (hi-lo)*scaled
                src = cover
                center = .5 * (src[:, (0, 2)].min(0) + src[:, (0, 2)].max(0))
            # The original elongated slot stays in the deck. Only the
            # surrounding sole is leveled to the new shared sheer.
            directions = loop[:, (0, 2)] - center
            slot = projected_rim(src, (0, 2), center, directions)
            slot[:, 1] = self.roof(slot[:, 2])
            lip = slot.copy()
            lip[:, (0, 2)] = center + (slot[:, (0, 2)] - center)*.95
            lip[:, 1] = self.roof(lip[:, 2]) - .035
            wooden = not self.end.bow
            transition(edit, loop, slot, lambda q: q + down, TIMBER if wooden else STEEL,
                       hole.label + "甲板孔边", armor=5, wooden=wooden, group=FLOOR)
            transition(edit, slot, lip, lambda q: q + down, SEAT,
                       hole.label + "甲板孔缘", armor=5)
            openings.append(lip)
        return openings


def turn_match(lower, upper, axis):
    x = unit([1., 0., 0.] - axis * axis[0])
    y = np.cross(axis, x)
    plane = np.stack((x, y), axis=1)

    def ray(points):
        v = (points - points.mean(0)) @ plane
        return v / np.linalg.norm(v, axis=1)[:, None]

    directions = ray(lower)
    options = [np.roll(ring, k, axis=0) for ring in (upper, upper[::-1]) for k in range(len(upper))]
    result = min(options, key=lambda v: float(np.linalg.norm(ray(v) - directions)))
    return result, plane, directions, ray(result)


def liner(edit, opening, exit):
    a, b = opening.throat, exit
    center_a = opening.source_lower.mean(0)
    center_b = opening.source_exit.mean(0)
    center_b[1] = b[:, 1].mean()
    # Keep the pipe axis on the actual recessed mouth plane, including the
    # inset applied when the source lip meets the rebuilt shell.
    _, _, basis = np.linalg.svd(a - a.mean(0))
    plane_normal = basis[-1]
    center_a -= plane_normal * ((center_a - a.mean(0)) @ plane_normal)
    length = np.linalg.norm(center_b - center_a)
    axis = (center_b - center_a) / length
    b, frame, a_directions, b_directions = turn_match(a, b, axis)
    centers = [center_a, center_b]
    bow = opening.label.startswith("艏")
    throat_min = .245 if bow else .219
    layers = [a]
    start = max(.25, ((a-center_a) @ axis).max()/length + .10)
    finish = min(.71, ((b-center_a) @ axis).min()/length - .075)
    if start >= finish:
        raise ValueError(("overlapping opening planes", opening.label, start, finish))
    for fraction in ((start, finish) if bow else ((start+finish)*.5,)):
        center = center_a * (1. - fraction) + center_b * fraction
        mixed = a_directions * (1. - fraction) + b_directions * fraction
        mixed /= np.linalg.norm(mixed, axis=1)[:, None]
        layers.append(center + throat_min * mixed @ frame.T)
    layers.append(b)
    backs = []
    for i, ring in enumerate(layers):
        center = centers[0] if i == 0 else centers[-1] if i == len(layers)-1 else ring.mean(0)
        direction = (ring - center) @ frame @ frame.T
        if i == len(layers)-1:
            direction = ring - center
            direction[:, 1] = 0.
        direction /= np.linalg.norm(direction, axis=1)[:, None]
        backs.append(ring + .075 * direction)
    ids = []
    for i, (r0, r1) in enumerate(zip(layers, layers[1:])):
        for k in range(len(r0)):
            j = (k+1) % len(r0)
            inner = [r0[k], r0[j], r1[j], r1[k]]
            outer = [backs[i][k], backs[i][j], backs[i+1][j], backs[i+1][k]]
            ids.append(edit.slab(HAWSE, inner, outer, LINER, role=opening.label + "锚链通道", armor=20))
    return {"name": opening.label, "ids": ids, "mouth": a.tolist(), "deck_exit": b.tolist(),
            "axis": [center_a.tolist(), center_b.tolist()], "source_mouth": opening.source_lower.tolist(),
            "source_deck_exit": opening.source_exit.tolist()}
