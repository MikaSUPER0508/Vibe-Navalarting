from dataclasses import dataclass

import numpy as np

from edit import BELOW, BOW_JOIN, REFLECT, SHELL, STERN_JOIN, WATER_COLORS
from inspect_inputs import HULL, WATER, cut, crossings

BOW_WINDOW = (4.28, 7.66, 5, 8)
FLAT_LEVELS = [-9.519, -9.02, -8.27, -7.52, -6.52, -5.52, -4.52, -3.7,
               -3.24, -2.52, -1.52, -1.04, -.52, 0., .52, 1.04, 1.54]


def extent_at(section, axis, value, result_axis, sign=1., default=np.nan):
    p = crossings(section, axis, [value], result_axis)[0]
    return max(p * sign, default=default) * sign


def deck_source_at(deck, z):
    v = cut(deck, 2, z).reshape(-1, 3)
    return v[np.argmax(abs(v[:, 0]))] if len(v) else None


def group_and_paint(y):
    for color, level in WATER_COLORS:
        if abs(y - level) < 1.e-7:
            return WATER, color
    return HULL, BELOW if y < -1.04 else SHELL


@dataclass
class End:
    bow: bool
    join: float
    level: np.ndarray
    rows: np.ndarray

    @property
    def role(self):
        return "艏" if self.bow else "艉"

    def sole(self):
        points = self.rows[-1].copy()
        points[:, 1] += .11
        return points


class Shape:
    def __init__(self, edit, bow, data):
        self.bow = bow
        self.sign = 1. if bow else -1.
        self.join = BOW_JOIN if bow else STERN_JOIN
        self.tip = 143.67283 if bow else -136.734
        prefix = "bow_1" if bow else "stern_25"
        self.hull, deck = data[prefix + "_0.0"], data[prefix + "_1.0"]
        r = [edit.meshes[i][0] for i in edit.groups[HULL] + edit.groups[WATER]
             if i not in edit.deleted and abs(extent(edit.meshes[i][0][:, 2], self.sign) - self.join) < .0002]
        seam = np.concatenate([v[abs(v[:, 2] - self.join) < .0002] for v in r])
        self.section_y = np.unique(seam[:, 1].round(5))
        self.section_x = np.array([max(seam[abs(seam[:, 1] - y) < .00006, 0]) for y in self.section_y])
        self.join_top = float(self.section_y[-1])
        self.ledge = min(abs(seam[np.isclose(seam[:, 1], 3.0775, atol=.00003), 0]))
        # The actual outer wood edge gives the sheer. Ease the splice onto that
        # line, including the small change of height at the stem and counter.
        sample = (np.r_[np.linspace(self.join, 142.98, 75), self.tip] if bow
                  else np.r_[np.linspace(self.join, -136.65, 75), self.tip])
        at = [deck_source_at(deck, z) for z in sample[:-1]]
        top = np.array([q[1] for q in at])
        adjust = (self.join_top + .11 - top[0]) * np.maximum(0., 1. - abs(sample[:-1] - self.join) / 9.)
        roof = np.r_[top + adjust, 9.19599 if bow else 5.667]
        self.roof_z = sample * self.sign
        self.roof_y = roof

    def top_y(self, z):
        return float(np.interp(z * self.sign, self.roof_z, self.roof_y)) - .11

    def top_width(self, z):
        y = self.top_y(z)
        section = cut(self.hull, 2, z)
        v = section.reshape(-1, 3)
        band = v[abs(v[:, 1] - y) < .235]
        return float(abs(band[:, 0]).max(initial=.025))

    def cut_row(self, y, inner=False):
        side = 1. if inner else -1.
        # Take the hull just below the armor ledge for its outside edge.
        eps = side * .000013 if abs(y - 3.0775) < .00001 and not self.bow else .000001
        return cut(self.hull, 1, y + eps)

    def first(self, y, inner=False):
        if inner:
            return self.ledge
        if not self.bow and y > 3.0775:
            xs = np.where(self.section_y == 3.0775, self.ledge, self.section_x)
            return float(np.interp(y, self.section_y, xs))
        return float(np.interp(y, self.section_y, self.section_x))

    def bow_row(self, y, upper):
        horiz = self.cut_row(y)
        z_tip = self.tip if upper else float(horiz[:, :, 2].max())
        lead = .85 if y < -1.52 else 1.26
        if upper:
            lead = 1.17
        late = z_tip - lead
        base = [114., 118., 122., 125.5, 128.45]
        if y >= BOW_WINDOW[0] - 1.e-7:
            z = np.r_[base, 131.85, 133.48, 134.82, 136.18,
                      136.18 + (late - 136.18) * np.array([.32, .64, 1.])]
        else:
            z = np.r_[base, 128.45 + (late - 128.45) * np.array([.24, .46, .64, .77, .87, .94, 1.])]

        def width(z0):
            return self.top_width(z0) if upper else extent_at(horiz, 2, z0, 0)

        x = np.array([width(t) for t in z])
        if BOW_WINDOW[0] < y < BOW_WINDOW[1] and not upper:
            # These are smooth continuation controls for the recess.  The
            # actual indentation is modeled by its own quad rings.
            x[6:8] = np.interp(z[6:8], [z[5], z[8]], [x[5], x[8]])
        dx = width(late - .07) - x[-1]
        slope = np.clip(.07 * x[-1] / (max(dx, .022) * lead), 1.03, 2.14)
        round_x = .035 + (x[-1] - .035) * np.array([.81, .64, .47, .31, .17, .075, 0.])
        q = round_x / x[-1]
        round_z = z_tip - lead * ((3. - slope) * q ** 2 + (slope - 2.) * q ** 3)
        x = np.r_[x, round_x]
        z = np.r_[z, round_z]
        h = [self.top_y(t) for t in z] if upper else np.full(len(z), y)
        x[0], h[0] = self.first(y), y
        return np.c_[x, h, z]

    def generate(self):
        levels = np.r_[FLAT_LEVELS, 2.19, 2.81, 3.0775, 3.68, 4.28,
                       4.87, 5.50, 6.12, 6.63, 7.66, self.join_top]
        rows = [self.bow_row(y, j == len(levels) - 1) for j, y in enumerate(levels)]
        return End(True, self.join, levels, np.asarray(rows))


def extent(v, sign):
    return max(v * sign) * sign


def perimeter(grid):
    """Cyclic boundary of a ruled block, retaining every edge contact node."""
    return np.r_[grid[0, :-1], grid[:-1, -1], grid[-1, :0:-1], grid[:0:-1, 0]]


def plate_inward(outer, side, depth=.14):
    inner = outer.copy()
    inner[:, 0] -= side * np.minimum(depth, abs(outer[:, 0]) * .62)
    return inner


def shell(edit, end):
    levels, rows = end.level, end.rows
    role = end.role
    lo, hi, c0, c1 = BOW_WINDOW
    i0, i1 = np.searchsorted(levels, (lo, hi))
    loop = perimeter(rows[i0:i1+1, c0:c1+1])
    for k, low in enumerate(levels[:-1]):
        group, paint = group_and_paint(low)
        bottom, top = rows[k:k+2]
        for j in range(len(bottom)-1):
            if i0 <= k < i1 and c0 <= j < c1:
                continue
            hollow = low >= 4.28 - 1.e-7 and j >= 4
            if hollow:
                for side in (1., -1.):
                    q = np.array([bottom[j], bottom[j+1], top[j+1], top[j]]) * [side, 1., 1.]
                    edit.slab(group, q, plate_inward(q, side), paint, role=role + "外板")
            else:
                q = np.array([bottom[j], bottom[j] * REFLECT, top[j] * REFLECT, top[j]])
                r = np.array([bottom[j+1], bottom[j+1] * REFLECT, top[j+1] * REFLECT, top[j+1]])
                edit.slab(group, q, r, paint, role=role + "船体")
        if low >= 4.28 - 1.e-7:
            q = np.array([bottom[-1], bottom[-1] * REFLECT, top[-1] * REFLECT, top[-1]])
            edit.slab(group, q, q + [0., 0., -.065], paint, role=role + "艏柱")
    return [loop, loop * REFLECT]
