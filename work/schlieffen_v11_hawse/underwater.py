from dataclasses import dataclass

import numpy as np

from common import HAWSE
from edit import marker
from inspect_inputs import HULL

Z_RANGE = (-73.94, 63.35)
MAX_FAIRING = .024
CONTACT = .00070


@dataclass
class Course:
    # Indices of width are [height, longitudinal station].
    corners: np.ndarray
    width: np.ndarray

    def native_vertices(self):
        ys, zs = self.corners
        v = []
        for j in (1, 0):
            for k in (0, 1):
                x = self.width[k, j]
                v += [[-x, ys[k], zs[j]], [x, ys[k], zs[j]]]
        return np.asarray(v)

    def sample(self, points):
        (a, b), (c, d) = self.corners
        u, v = ((points - (a, c)) / (b-a, d-c)).T
        p, q = self.width[0]
        r, s = self.width[1]
        return np.where(u+v > 1., (u+v-1.)*s+(1.-u)*q+(1.-v)*r,
                        (1.-u-v)*p+u*r+v*q)

    def edge(self, axis, side, values):
        w = np.take(self.width, side, axis=axis)
        return np.interp(values, self.corners[1-axis], w)


def identify(v):
    corners = np.array([[v[:, ax].min(), v[:, ax].max()] for ax in (1, 2)]).round(5)
    if (np.ptp(corners, axis=1) < .0001).any():
        return None
    w = np.array([[v[5, 0], v[1, 0]], [v[7, 0], v[3, 0]]])
    c = Course(corners, w)
    return c if np.max(np.abs(c.native_vertices()-v)) < .00012 else None


def local_samples(c):
    a, b = c.corners
    us = np.linspace(*a, 7)
    vs = np.linspace(*b, 13)
    return np.stack(np.meshgrid(us, vs, indexing="ij"), axis=-1).reshape(-1, 2)


def merge(ca, cb, axis):
    span = ca.corners.copy()
    span[axis, 1] = cb.corners[axis, 1]
    w = np.stack((np.take(ca.width, 0, axis=axis), np.take(cb.width, 1, axis=axis)), axis=axis)
    return Course(span, w)


def touching(a, b, axis, direction):
    if abs(a.corners[axis, direction] - b.corners[axis, 1-direction]) > .00008:
        return None
    c = max(a.corners[1-axis, 0], b.corners[1-axis, 0])
    d = min(a.corners[1-axis, 1], b.corners[1-axis, 1])
    return (c, d) if d-c > .00008 else None


def simulate_merge(table, i, j, axis):
    a, b = table[i], table[j]
    result = merge(a, b, axis)
    normal = 1-axis
    modifications = {i: result}
    for k, c in table.items():
        if k in (i, j):
            continue
        for side in (0, 1):
            overlap = touching(result, c, normal, side)
            if overlap is None:
                continue
            points = c.corners[axis]
            mask = (points >= result.corners[axis, 0]-.00005) & (points <= result.corners[axis, 1]+.00005)
            widths = c.width.copy()
            if normal == 0:
                widths[1-side, mask] = result.edge(normal, side, points[mask])
            else:
                widths[mask, 1-side] = result.edge(normal, side, points[mask])
            cand = Course(c.corners, widths)
            if np.max(np.abs(result.edge(normal, side, overlap)-cand.edge(normal, 1-side, overlap))) > CONTACT:
                return None
            if np.max(abs(cand.width-c.width)) > 1.e-6:
                modifications[k] = cand

    def valid(note, c):
        for k, b0 in table.items():
            if k in (i, j, note):
                continue
            b = modifications.get(k, b0)
            for dim in (0, 1):
                for side in (0, 1):
                    overlap = touching(c, b, dim, side)
                    if overlap is not None:
                        err = np.max(abs(c.edge(dim, side, overlap)-b.edge(dim, 1-side, overlap)))
                        if err > CONTACT:
                            return False
        return True

    for old in (a, b):
        pts = local_samples(old)
        if max(abs(result.sample(pts)-old.sample(pts))) > MAX_FAIRING:
            return None
    if not all(valid(k, c) for k, c in modifications.items()):
        return None
    return modifications


def simplify(edit):
    table, keys = {}, {}
    original_by_id = {}
    for i in edit.groups[HULL]:
        p = edit.parts[i]
        if p.get("id") != "701":
            continue
        v = edit.meshes[i][0]
        if v[:, 1].max() > -2.51999 or v[:, 2].min() < Z_RANGE[0]-.0001 or v[:, 2].max() > Z_RANGE[1]+.0001:
            continue
        c = identify(v)
        if c is not None:
            table[i] = original_by_id[i] = c
            keys[i] = (tuple(edit.owners[i]), marker(p))
    # No changes at the top or end envelope. At a retained inter-part edge,
    # nearby strakes can follow the same fairing line using shared vertices.
    changes, moves = {}, []
    for axis in (1, 0, 1):
        more = True
        while more:
            more = False
            faces = {}
            for i, c in table.items():
                faces.setdefault((keys[i], tuple(c.corners[1-axis]), c.corners[axis, 0]), []).append(i)
            for i, old in list(table.items()):
                c = table[i]
                candidates = faces.get((keys[i], tuple(c.corners[1-axis]), c.corners[axis, 1]), ())
                for j in candidates:
                    if j not in table or j == i:
                        continue
                    other = table[j]
                    if np.max(abs(np.take(c.width,1,axis=axis)-np.take(other.width,0,axis=axis))) > CONTACT:
                        continue
                    update = simulate_merge(table, i, j, axis)
                    if update is None:
                        continue
                    # Keep the original interfaces at both ends of the work zone and
                    # at the upper strake, even when the neighboring cell has no part here.
                    all_old = [table[i], table[j]] + [table[k] for k in update if k != i]
                    all_new = list(update.values())
                    if not same_envelope(all_old, all_new):
                        continue
                    changes.update(update)
                    table.update(update)
                    del table[j]
                    changes.pop(j, None)
                    edit.deleted[j] = "水下中段合板"
                    moves.append([i, j, axis])
                    more = True
                    break
                if more:
                    break
    # Verify cumulative fairing against the actual original courses.
    error = 0.
    for old in original_by_id.values():
        pts = local_samples(old)
        for c in table.values():
            sel = ((pts>=c.corners[:,0]-.00001)&(pts<=c.corners[:,1]+.00001)).all(1)
            if sel.any():
                error = max(error, float(max(abs(old.sample(pts[sel])-c.sample(pts[sel])))))
    if not moves or error > .028:
        raise ValueError(("underwater fairing exceeded target", len(moves), error))
    for i, c in changes.items():
        edit.modified[i] = edit.replace_701(edit.parts[i], c.native_vertices())
    edit.plan["underwater"] = {"merged": moves, "region_z": Z_RANGE, "max_sample_m": error,
                               "source_parts": len(original_by_id), "final_parts": len(table),
                               "changed_ids": sorted(changes)}
    print("Underbody", len(original_by_id), "→", len(table), "max shape change", round(error*1000, 2), "mm")


def same_envelope(before, after):
    for axis, value, side in ((0,-2.52,1), (1,Z_RANGE[0],0), (1,Z_RANGE[1],1)):
        aa = [c for c in before if abs(c.corners[axis,side]-value)<.00004]
        bb = [c for c in after if abs(c.corners[axis,side]-value)<.00004]
        for a in aa:
            for b in bb:
                z = (max(a.corners[1-axis,0], b.corners[1-axis,0]), min(a.corners[1-axis,1], b.corners[1-axis,1]))
                if z[1]-z[0] > .0001 and np.max(abs(a.edge(axis,side,z)-b.edge(axis,side,z)))>.00045:
                    return False
    return True