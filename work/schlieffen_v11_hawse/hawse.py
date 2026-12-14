from dataclasses import dataclass

import numpy as np

from apertures import Deck, transition
from common import v10_plan
from edit import REFLECT, SHELL, STEEL, TIMBER, unit
from inspect_inputs import FLOOR, HAWSE
from loft import End, perimeter
from stern import ANCHOR_HEIGHT

COLLAR = "7D858A"
WELL = "646E74"
PIPE = "455059"
JOINT = .955


def frame_for(normal, horizontal):
    n = unit(normal)
    x = unit(horizontal-n*(horizontal@n))
    return np.stack((x, n, np.cross(x, n)), axis=1)


def even_directions(points, middle, frame, radii):
    xy = ((points-middle) @ frame)[:, [0, 2]] / radii
    angles = np.unwrap(np.arctan2(xy[:, 1], xy[:, 0]))
    sign = np.sign(angles[-1]-angles[0])
    angular_step = sign*2.*np.pi/len(angles)
    phases = np.arange(len(angles))*angular_step
    phase = float(np.mean(angles-phases))
    return np.c_[np.cos(phases+phase), np.sin(phases+phase)]


@dataclass
class Tube:
    center: np.ndarray
    frame: np.ndarray
    radii: np.ndarray
    span: tuple
    instance: int = 0

    def points(self, param, amount, along):
        return self.center + self.frame[:, 1]*along + (param*self.radii*amount) @ self.frame[:, [0, 2]].T

    def install(self, edit, color, role):
        lo, hi = self.span
        v = self.center + self.frame[:, 1]*(lo+hi)*.5
        self.instance = edit.pipe(v, self.frame, [self.radii[0]*2., hi-lo, self.radii[1]*2.], color, role)


def deck_outline(deck, n, side):
    steps = n//2 - (len(deck.patch)-1)
    assert steps >= 1
    scale = np.linspace(0., side, steps+1) if deck.end.bow else np.linspace(-1., 1., steps+1)
    grid = np.array([deck.inner(z)*[s, 1., 1.] for z in deck.patch for s in scale])
    return perimeter(grid.reshape(len(deck.patch), len(scale), 3))


def deck_ring(edit, opening, end, n):
    deck = Deck(end)
    label = opening["name"]
    side = -1. if label.endswith("左舷") else 1.
    bounds = np.asarray(opening["source_deck_exit"])
    x, z = (bounds.min(0)+bounds.max(0))[[0, 2]]*.5
    y = float(deck.roof(z))
    gradient = float((deck.roof(z+.08)-deck.roof(z-.08))/.16)
    frame = frame_for(np.array([0., 1., -gradient]), np.array([1., 0., 0.]))
    radii = np.ptp(bounds[:, [0, 2]], axis=0)*.5 + ([.020, .04] if end.bow else [.016, .028])
    ring = Tube(np.array([x, y, z]), frame, radii, (-.175, .065 if end.bow else .052))
    ring.install(edit, COLLAR, label + "甲板整件出链环")
    outer = deck_outline(deck, n, side)
    dirs = even_directions(outer, ring.center, ring.frame, ring.radii)
    edge = ring.points(dirs, JOINT, 0.)
    edge[:, 1] = deck.roof(edge[:, 2])
    transition(edit, outer, edge, lambda q: q+[0., -.11, 0.], STEEL if end.bow else TIMBER,
               label + "甲板开口整板", armor=5, wooden=not end.bow, group=FLOOR)
    return ring, dirs, edge


def stern_window(rows):
    ref_bottom, ref_top = rows[-2:]
    y0, y1 = ANCHOR_HEIGHT
    blend = (y0-ref_bottom[:, 1])/(ref_top[:, 1]-ref_bottom[:, 1])
    a = np.flatnonzero(ref_bottom[:, 0]+blend*(ref_top[:, 0]-ref_bottom[:, 0]) > .51)[-1]
    bottom = np.r_[ref_bottom[a:]*REFLECT, ref_bottom[a:][::-1]]
    top = np.r_[ref_top[a:]*REFLECT, ref_top[a:][::-1]]

    def at(y):
        t = (y-bottom[:, 1])/(top[:, 1]-bottom[:, 1])
        return bottom+(top-bottom)*t[:, None]
    return perimeter(np.array([at(y0), at(y1)])), at


def external_ring(edit, opening, end):
    label = opening["name"]
    a, b = np.asarray(opening["axis"])
    src = np.asarray(opening["source_mouth"])
    _, _, directions = np.linalg.svd(src-src.mean(0))
    normal = directions[-1]
    if end.bow:
        side = -1. if label.endswith("左舷") else 1.
        normal = normal*np.sign(normal[0]*side)
        # The broad pocket still sits on the ship-side source outline. The
        # one-piece annulus sits visibly below that outline on the well floor.
        c = a-normal*.22 + unit(b-a)*.10
        frame = frame_for(.78*normal - .34*unit(b-a), np.array([0., 1., 0.]))
        ring = Tube(c, frame, np.array([.383, .515]), (-.13, .071))
        outer = np.asarray(opening["mouth"])
        paint = WELL
        offset = -normal*.098
    else:
        normal = normal*(-np.sign(normal[2]))
        outer, skin = stern_window(end.rows)
        c = src.mean(0)
        section = skin(c[1])
        c[2] = np.interp(c[0], section[:, 0], section[:, 2])
        frame = frame_for(normal, np.array([1., 0., 0.]))
        ring = Tube(c, frame, np.array([.426, .585]), (-.178, .084))
        paint = SHELL
        offset = np.array([0., 0., .105])
    ring.install(edit, COLLAR, label + "舷外整件环口")
    dirs = even_directions(outer, ring.center, ring.frame, ring.radii)
    seat = ring.points(dirs, JOINT, -.031)
    transition(edit, outer, seat, lambda q: q+offset, paint, label + "整圈承托槽底",
               armor=20 if end.bow else 0)
    return ring, dirs, seat


def connector(edit, near, far, a, b, label):
    # Through the back of each annulus, thicken outward from the clear opening.
    ring0 = a
    ring1 = b
    for i in range(len(near)):
        j = (i+1) % len(near)
        q = np.array([near[i], near[j], far[j], far[i]])
        w = np.array([ring0[i], ring0[j], ring1[j], ring1[i]])
        edit.slab(HAWSE, q, w, WELL, role=label, armor=20)


def bore(edit, opening, low, hi):
    label = opening["name"]
    a_ring, a_dirs, a_seat = low
    b_ring, b_dirs, b_seat = hi
    lower_s = a_ring.span[0]+.027
    upper_s = b_ring.span[0]+.028
    a_mid = a_ring.center+a_ring.frame[:, 1]*lower_s
    b_mid = b_ring.center+b_ring.frame[:, 1]*upper_s
    a_fit = a_ring.points(a_dirs, JOINT, lower_s)
    b_fit = b_ring.points(b_dirs, JOINT, upper_s)
    direction = unit(b_mid-a_mid)
    length = np.linalg.norm(b_mid-a_mid)
    frame = frame_for(direction, np.array([1., 0., 0.]))
    aa = float(((a_fit-a_mid)@direction).max())+.245
    bb = float(((b_fit-a_mid)@direction).min())-.245
    assert aa < bb
    rad = .275 if label.startswith("艏") else .199
    core = Tube(a_mid, frame, np.array([rad, rad]), (aa-.046, bb+.046))
    core.install(edit, PIPE, label + "整件贯通内管")
    joints = []
    for is_a, ring, dirs, pts, k, rear in ((True,a_ring,a_dirs,a_fit,aa,lower_s),
                                          (False,b_ring,b_dirs,b_fit,bb,upper_s)):
        local_center = a_mid+direction*k
        param = even_directions(pts, pts.mean(0), frame, core.radii)
        c_fit = core.points(param, JOINT, k)
        c_back = core.points(param, 1.19, k)
        r_back = pts + (c_back-c_fit)
        role = label + ("锚窝底座至导管" if is_a else "导管至甲板出口座")
        connector(edit, pts, c_fit, r_back, c_back, role)
        joints.extend([(ring.instance, pts.tolist()), (core.instance, c_fit.tolist())])
    joints.extend([(a_ring.instance, a_seat.tolist()), (b_ring.instance, b_seat.tolist())])
    return dict(name=label, axis=[a_mid.tolist(), b_mid.tolist()], exterior=a_ring.instance,
                deck_end=b_ring.instance, barrel=core.instance, joints=joints,
                mouth=a_ring.points(a_dirs,.9,a_ring.span[1]).tolist(),
                deck_exit=b_ring.points(b_dirs,.9,b_ring.span[1]).tolist(),
                source_mouth=opening["source_mouth"], source_deck_exit=opening["source_deck_exit"])


def refit(edit):
    plan = v10_plan()
    labels = ("甲板孔边", "甲板孔缘", "锚链通道", "艉锚口外板", "艉锚口斜壁")
    for i, (group, role) in plan["new"].items():
        if any(role.endswith(t) for t in labels):
            edit.deleted[int(i)] = "锚道与环口重装"
    edit.plan["openings"] = []
    edit.plan["end_profiles"] = plan["end_profiles"]
    for item in plan["openings"]:
        bow = item["name"].startswith("艏")
        old = plan["end_profiles"]["艏" if bow else "艉"]
        end = End(bow, old["splice_z_m"], np.asarray(old["course_y_m"]), np.asarray(old["guide_rings"]))
        low = external_ring(edit, item, end)
        hi = deck_ring(edit, item, end, len(low[1]))
        edit.plan["openings"].append(bore(edit, item, low, hi))