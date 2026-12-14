import numpy as np

from edit import REFLECT, SHELL
from inspect_inputs import HULL, crossings
from loft import FLAT_LEVELS, End, Shape, deck_source_at, extent_at, group_and_paint, perimeter, plate_inward

FORE_STATIONS = np.array([-106., -112.0, -116.7, -121.0, -125.5])
TRANSITION = len(FORE_STATIONS) - 1
ANCHOR_HEIGHT = (1.73, 3.22)
COUNTER_ANGLES = np.array([15.1, 18., 23., 32., 46., 62., 77., 85.])


def counter_curve(source, start_x, radius):
    """Take the two curves on the same tangent bearings so the long panels stay fair."""
    angles = np.radians(COUNTER_ANGLES)
    normals = np.stack((np.cos(angles), np.sin(angles)), axis=1)
    support = (source @ normals.T).max(0)
    support += radius*(1. - normals[:, 1])*np.clip((COUNTER_ANGLES - COUNTER_ANGLES[0])/28., 0., 1.)
    start = np.array([start_x, -FORE_STATIONS[-1]])
    support[0] = normals[0] @ start
    points = [np.linalg.solve(normals[k:k+2], support[k:k+2]) for k in range(len(normals)-1)]
    x_last = .021
    points.append([x_last, (support[-1] - normals[-1, 0]*x_last)/normals[-1, 1]])
    coords = np.array(points)
    if (np.diff(coords[:, 0]) >= 0).any() or (np.diff(coords[:, 1]) <= 0).any():
        raise ValueError(("stern tangent sequence", coords.round(5).tolist()))
    return coords * [1., -1.]


class Stern(End):
    """The counter is lofted between the top of the belt and the deck edge."""

    def __init__(self, edit, data):
        shape = Shape(edit, False, data)
        deck = data["stern_25_1.0"]
        zz = np.linspace(FORE_STATIONS[-1], shape.tip + .000002, 401)
        source_width = np.array([abs(deck_source_at(deck, z)[0]) for z in zz])
        source_width += np.minimum(.026, source_width*.16)
        top_fore = np.array([shape.top_width(z) for z in FORE_STATIONS])
        top_arc = counter_curve(np.c_[source_width, -zz], top_fore[-1], .045)
        top_z = np.r_[FORE_STATIONS, top_arc[:, 1]]
        top_x = np.r_[top_fore, top_arc[:, 0]]
        top_y = np.array([shape.top_y(z) for z in top_z])
        top_x[0], top_y[0] = shape.first(shape.join_top), shape.join_top
        top = np.c_[top_x, top_y, top_z]

        levels = np.asarray(FLAT_LEVELS[:-1])
        water = shape.cut_row(1.04)
        wc = extent_at(water, 0, .05, 2, -1.)
        wz = np.linspace(FORE_STATIONS[-1], wc, 401)
        widths = np.array([max(xs, default=.05) for xs in crossings(water, 2, wz, 0)])
        water_fore = [extent_at(water, 2, p, 0) for p in FORE_STATIONS]
        water_arc = counter_curve(np.c_[widths, -wz], water_fore[-1], .22)
        reference = np.r_[FORE_STATIONS, water_arc[:, 1]]
        rows = []
        for y in levels:
            line = shape.cut_row(y)
            if y == 1.04:
                x, z = np.r_[water_fore, water_arc[:, 0]], reference
            else:
                tip = extent_at(line, 0, .056, 2, -1.)
                z = shape.join + (reference-shape.join)*(tip-shape.join)/(reference[-1]-shape.join)
                x = np.array([extent_at(line, 2, p, 0) for p in z])
            x[0] = shape.first(y)
            rows.append(np.c_[x, np.full(len(z), y), z])
        belt = rows[-1]
        join_levels = [1.04, 1.54, 2.81, 3.0775, 3.0775, 4.28, shape.join_top]
        before = []
        for k, y in enumerate(join_levels):
            inner = k > 0 and y == join_levels[k-1]
            line = shape.cut_row(y + .115 if inner else y)
            w = np.array([extent_at(line, 2, p, 0) for p in FORE_STATIONS[:TRANSITION+1]])
            w[0] = shape.first(y, inner)
            h = np.full(len(w), y)
            normalized = (y-1.04)/(shape.join_top-1.04)
            straight = belt[:len(w), 0] + (top[:len(w), 0]-belt[:len(w), 0])*normalized
            w = w*np.array([1., 1., .84, .40, 0.]) + straight*np.array([0., 0., .16, .60, 1.])
            h[-1] = belt[TRANSITION, 1] + (top[TRANSITION, 1]-belt[TRANSITION, 1])*normalized
            before.append(np.c_[w, h, FORE_STATIONS[:len(w)]])
        before[0] = belt[:TRANSITION+1]
        before[-1] = top[:TRANSITION+1]
        self.transition = np.asarray(before)
        # Each central plate follows the same two hull curves as its
        # neighbors.  Cut just the height occupied by the hawse opening.
        t = (ANCHOR_HEIGHT[0]-belt[:, 1])/(top[:, 1]-belt[:, 1])
        width_at_opening = belt[:, 0] + t*(top[:, 0]-belt[:, 0])
        self.anchor_start = np.flatnonzero(width_at_opening > .51)[-1]
        self.arc_lower = np.r_[belt[self.anchor_start:]*REFLECT, belt[self.anchor_start:][::-1]]
        self.arc_upper = np.r_[top[self.anchor_start:]*REFLECT, top[self.anchor_start:][::-1]]
        super().__init__(False, shape.join, levels, np.r_[rows, [top]])

    def opening_skin(self, x, y):
        a, b = self.arc_lower, self.arc_upper
        section = a + ((y-a[:, 1])/(b[:, 1]-a[:, 1]))[:, None]*(b-a)
        return float(np.interp(x, section[:, 0], section[:, 2]))

    def body(self, edit):
        def transverse(row, j, upper):
            return np.array([row[j], row[j]*REFLECT, upper[j]*REFLECT, upper[j]])

        for k, (low, high) in enumerate(zip(self.rows[:-2], self.rows[1:-1])):
            group, color = group_and_paint(self.level[k])
            for j in range(len(low)-1):
                edit.slab(group, transverse(low, j, high), transverse(low, j+1, high),
                          color, role="艉水下与装甲带")
        for k, (low, high) in enumerate(zip(self.transition, self.transition[1:])):
            if k == 3:
                continue
            for j in range(TRANSITION):
                edit.slab(HULL, transverse(low, j, high), transverse(low, j+1, high),
                          SHELL, role="艉部装甲肩过渡")
        low, high = self.rows[-2:]
        for j in range(TRANSITION, self.anchor_start):
            for side in (1., -1.):
                q = np.array([low[j], low[j+1], high[j+1], high[j]]) * [side, 1, 1]
                edit.slab(HULL, q, plate_inward(q, side, .16), SHELL, role="艉竖向外板")
        a, b = self.arc_lower, self.arc_upper
        p, q = [a + ((y-a[:, 1])/(b[:, 1]-a[:, 1]))[:, None]*(b-a) for y in ANCHOR_HEIGHT]
        for r, s in ((a, p), (q, b)):
            for j in range(len(r)-1):
                panel = np.array([r[j], r[j+1], s[j+1], s[j]])
                edit.slab(HULL, panel, panel + [0., 0., .13], SHELL, role="艉锚口上下长板")
        return [perimeter(np.array([p, q]))]
