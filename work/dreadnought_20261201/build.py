import math
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from source_geometry import HERE, hull_and_groups, slice_segments

sys.path.insert(0, str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts'))
from native_geometry import fmt, make_round_hull


OUTPUT = HERE.parents[1] / 'outputs' / 'Dreadnought_Type0_Rough.na'
RED, HULL, STEEL, EDGE = '743B32', '646E75', '858E92', '737D82'
LEVELS = [-8.8305, -8.53, -7.93, -7.06, -5.79, -4.31, -2.06, 0, 2.05]


def envelope(segments, height):
    a, b = segments[:, 0], segments[:, 1]
    level = float(np.clip(height, segments[:, :, 1].min(), segments[:, :, 1].max()))
    matches = segments[np.abs(segments[:, :, 1] - level) <= 0.000003]
    hits = (a[:, 1] < level) != (b[:, 1] < level)
    a, b = a[hits], b[hits]
    along = (level - a[:, 1]) / (b[:, 1] - a[:, 1])
    return max(0.004, np.max(np.abs(np.concatenate((matches[:, 0], a[:, 0] + along * (b[:, 0] - a[:, 0])))), initial=0))


def zero(root, position, angles, length, height, back, front, color,
         back_spread=0, front_spread=0, height_scale=1, height_offset=0, curve=0):
    part = ET.SubElement(root, 'part', id='0', instanceId=str(len(root) + 1))
    # Native fields accept full dimensions and spreads, with independent end-ring heights.
    data = dict(length=length, height=height, frontWidth=front, backWidth=back,
                frontSpread=front_spread, backSpread=back_spread, upCurve=curve,
                downCurve=curve, heightScale=height_scale, heightOffset=height_offset)
    ET.SubElement(part, 'data', {key: fmt(v) for key, v in data.items()})
    for name, values in (('position', position), ('rotation', angles), ('scale', (1, 1, 1))):
        ET.SubElement(part, name, {axis: fmt(v) for axis, v in zip('xyz', values)})
    ET.SubElement(part, 'color', hex=color, gloss='0')
    ET.SubElement(part, 'armor', value='5')
    return part


def wedge(root, triangle, color):
    # Put the longest edge on the full ring so the apex projects inside that ring.
    corners = np.asarray(triangle)
    yz = corners[:, :2]
    edge = np.roll(yz, -1, axis=0) - yz
    length = np.linalg.norm(edge, axis=1)
    i = int(np.argmax(length))
    a, b, c = corners[[i, (i + 1) % 3, (i + 2) % 3]]
    axis_y = (b[:2] - a[:2]) / length[i]
    axis_z = np.array([-axis_y[1], axis_y[0]])
    distance = (c[:2] - a[:2]) @ axis_z
    if distance < 0:
        a, b = b, a
        axis_y, axis_z, distance = -axis_y, -axis_z, -distance
    if distance < 0.00006:
        return
    back_center = (a[:2] + b[:2]) / 2
    center = back_center + axis_z * (distance / 2)
    offset = ((c[:2] - back_center) @ axis_y) / length[i]
    angle = math.degrees(math.atan2(axis_y[1], axis_y[0])) % 360
    zero(root, (0, *center), (angle, 0, 0), distance, length[i],
         2*a[2], 2*c[2], color, back_spread=2*(b[2]-a[2]),
         height_scale=0, height_offset=offset)


def band(root, za, zb, back, front, color, split=False):
    ya, wa = map(np.asarray, back)
    yb, wb = map(np.asarray, front)
    ha, hb = ya[1] - ya[0], yb[1] - yb[0]
    if max(ha, hb) < 0.00006:
        return
    yaw = 0
    if hb > ha:
        ya, yb, wa, wb, ha, hb = yb, ya, wb, wa, hb, ha
        yaw = 180
    if not split and ya[0] <= yb[0] + 1e-8 and ya[1] >= yb[1] - 1e-8:
        zero(root, (0, ya.mean(), (za+zb)/2), (0, yaw, 0), zb-za, ha, 2*wa[0], 2*wb[0], color,
             2*(wa[1]-wa[0]), 2*(wb[1]-wb[0]), hb/ha, (yb.mean()-ya.mean())/ha)
        return

    if yaw == 180:
        za, zb = zb, za
    a, b = [(y, za, w) for y, w in zip(ya, wa)]
    c, d = [(y, zb, w) for y, w in zip(yb, wb)]
    wedge(root, (a, b, d), color)
    wedge(root, (a, d, c), color)


def section_grid(hull, mid):
    aft_end, fore_end = hull[:, :, 2].min(), hull[:, :, 2].max()
    z_transition = 58.58
    points = mid.reshape(-1, 3)
    start = points[:, 2].max()

    def section(z):
        query = float(np.clip(z, aft_end + 0.0001, fore_end - 0.0001))
        query += 0.000015
        cut = slice_segments(hull, 2, query)
        low, high = cut[:, :, 1].min(), cut[:, :, 1].max()
        fair_stern = -70.34 < z < -69.05
        if fair_stern:
            low = float(np.interp(z, [-70.34, -69.05], [-4.439, -4.479]))
        main = high if z < 42.331 else min(high, 4.647 + (z - 42.331)*0.016)
        levels = np.r_[np.clip(LEVELS, low, main), main]
        widths = [envelope(cut, y) for y in levels]
        if fair_stern:
            for i, y in enumerate(levels):
                if y <= low + 1e-8:
                    widths[i] = np.interp(z, [-70.34, -69.05], [.205,.34])
        # Before the forecastle blends into the shell, the wing decks have a clear step.
        if 42.331 <= z <= z_transition:
            shell_points = cut.reshape(-1,3)
            adjacent = shell_points[abs(shell_points[:, 1] - main) < 0.05]
            if len(adjacent):
                widths[-1] = max(widths[-1], np.abs(adjacent[:, 0]).max())
        if z == aft_end or z == fore_end:
            extrema = hull.reshape(-1,3)
            ymin = extrema[np.isclose(extrema[:,2], z, atol=1e-7, rtol=0),1].mean()
            levels[:] = ymin
            widths[:] = [0.004] * len(levels)
        return np.asarray(levels), np.asarray(widths), cut, high

    seeds = [aft_end, -78.61, -74.5, -65.0, -59.1, -54.747, -47.282,
             -32.1, -17.408, -9.938, 2.0, 18.5, start, 42.3315, 48.2, z_transition,
             63.0, 68.9, 72.8, 75.35, 78.40, 78.48, 79.3, 80.55, fore_end]
    samples = sorted(set(np.r_[np.arange(-79.25, 81, 0.20), seeds]))
    cache = {z: section(z) for z in samples}

    def worst(a, b):
        left, right = cache[a], cache[b]
        gap = b - a
        errors = []
        for z in samples:
            if not a + 0.13 < z < b - 0.13:
                continue
            t = (z - a)/gap
            level, width, *_ = cache[z]
            ey = abs(level - (1-t)*left[0] - t*right[0])
            ex = abs(width - (1-t)*left[1] - t*right[1])
            # Shape the underwater ends and the deck sheer with the same station set.
            errors.append((max(ey.max(), ex.max()), z))
        return max(errors, default=(0, a))

    stations = sorted(seeds)
    while len(stations) < 39:
        _, at = max(worst(a,b) for a,b in zip(stations, stations[1:]))
        stations = sorted([*stations, at])
    return stations, section, z_transition, start


def hull_parts(root, hull, components):
    mid = components['midfront_115_0'][0]
    forecastle = components['bow_1_1'][10]
    initial, source_section, transition, start = section_grid(hull, mid)
    aft_joint = -54.747
    original = [(z, *source_section(z)[:2]) for z in initial]
    twist = []
    for (a, ya, wa), (b, yb, wb) in zip(original, original[1:]):
        for i in range(len(ya) - 1):
            if min(ya[i+1]-ya[i],yb[i+1]-yb[i]) > 0.12 and b-a > 0.10:
                score = abs((wa[i+1]-wa[i]) - (wb[i+1]-wb[i]))
                twist.append((score, a, b, i))
    splits = {(a,b,i) for score,a,b,i in sorted(twist, reverse=True)[:33]
              if score > .23 and a >= aft_joint and b <= transition}

    # Fit the rounded counter and the keel's upward sweep independently of the parallel body.
    stern = [initial[0], -79.05, -78.57, -77.72, -75.0, -72.20, -69.45, -67.05,
             -65.46, -63.20, -61.02, -59.53, -58.80]
    middle = [z for z in initial if aft_joint <= z <= transition]
    bow = [60.6, 63.2, 67.7, 71.8, 74.4, 76.5, 77.76, 78.432,
           78.48, 78.73, 79.30, 80.14, 80.72, initial[-1]]
    stations = [*stern, *middle, *bow]

    def section(z):
        y,x,cut,top = source_section(z)
        if -78.57 <= z <= -65.46:
            zs = [-78.57,-77.72,-75,-72.2,-69.45,-67.05,-65.46]
            base_widths = [.20,.28,.46,.70,1.02,1.43,1.99]
            x[np.isclose(y,y[0],atol=1e-7,rtol=0)] = np.interp(z,zs,base_widths)
        if z >= 67.7:
            for a, b in ((0,2),(4,6)):
                if y[b]-y[a] > 1e-7:
                    x[a+1] = np.interp(y[a+1],y[[a,b]],x[[a,b]])
        return y,x,cut,top

    all_stations = [(z, *section(z)[:2]) for z in stations]
    for (a, ya, wa), (b, yb, wb) in zip(all_stations, all_stations[1:]):
        layers = [(i,i+1) for i in range(len(ya)-1)]
        if a >= 67.7:
            layers = [(0,2),(2,3),(3,4),(4,6),(6,7),(7,8),(8,9)]
        for i,j in layers:
            color = RED if i < LEVELS.index(0) else HULL
            band(root, a, b, (ya[[i,j]], wa[[i,j]]), (yb[[i,j]], wb[[i,j]]), color,
                 split=(a,b,i) in splits)
    hull_count = len(root)

    ends = [z for z in stations if start <= z <= 78.48]
    ends = sorted(set(ends + [55.5]))

    def upper(z):
        main, widths, cut, high = section(z)
        if z <= 42.3315:
            cross = slice_segments(forecastle, 2, np.clip(z, 34.865, 42.331))
            peak = 7.108 + (z-start)*0.0108
            hw = abs(cross[:, :, 0]).max() if cross.size else 5.81
        else:
            peak = high
            hw = envelope(cut, peak-min(.045, max(0., (78.44-z)*.8)))
        foot = main[-1]
        if z <= transition:
            foot -= 0.065
            bottom_width = min(hw-.025,widths[-1])
        else:
            bottom_width = widths[-1]
        shoulder = max(foot, peak - 0.86)
        # Side flare forward of the forecastle shoulders.
        shoulder_width = hw if z <= transition else envelope(cut, shoulder)
        if z in (transition,67.7):
            shoulder_width = float(np.interp(shoulder,[foot,peak],[bottom_width,hw]))
        if peak-foot < 0.001:
            shoulder_width = hw = bottom_width
        return np.array([foot, shoulder, peak]), np.array([bottom_width, shoulder_width, hw])

    upper_stations = [(z, *upper(z)) for z in ends]
    for (a, ya, wa), (b, yb, wb) in zip(upper_stations, upper_stations[1:]):
        # The roughly plumb forecastle aft of the blend does not need two vertical tiers.
        if b <= transition or a >= 67.7:
            band(root, a, b, (ya[[0,2]], wa[[0,2]]), (yb[[0,2]], wb[[0,2]]), HULL)
        else:
            for i in range(2):
                band(root, a, b, (ya[i:i+2], wa[i:i+2]), (yb[i:i+2], wb[i:i+2]), HULL)
    return hull_count, len(root), stations


def box(root, x, bottom, top, a, b, width, color=STEEL, front=None):
    return zero(root, (x, (top+bottom)/2, (a+b)/2), (0,0,0), b-a, top-bottom,
                width, width if front is None else front, color)


def tiers(root, bottom, top, plan, color=STEEL, x=0):
    for (a, wa), (b, wb) in zip(plan, plan[1:]):
        box(root, x, bottom, top, a,b,2*wa,color,front=2*wb)


def rod(root, a, ra, b, rb=None, color=STEEL):
    element = make_round_hull(len(root) + 1, a, ra, b, ra if rb is None else rb,
                              color=color, armor=5)
    root.append(element)


def capsule(root, bottom, top, zmin, zmax, radius, color):
    # The flat-sided stack body joins the same sampled rounded corners throughout its height.
    z0, z1 = zmin + radius, zmax - radius
    widths = radius * np.sin(np.radians([4, 30, 60, 90]))
    offset = radius * np.cos(np.radians([4, 30, 60, 90]))
    plan = list(zip(z0-offset,widths)) + list(zip((z1+offset)[::-1], widths[::-1]))
    if not z0 < z1:
        raise ValueError('Capsule needs a straight middle section')
    tiers(root, bottom, top, plan, color)
    return np.asarray(plan)


def edge_wall(root, xz1, xz2, bottom, top, thickness, color, extension=0.0):
    a, b = np.asarray(xz1), np.asarray(xz2)
    dx, dz = b-a
    x,z = (a+b)/2
    yaw = math.degrees(math.atan2(dx, dz)) % 360
    zero(root,(x,(top+bottom)/2,z),(0,yaw,0),math.hypot(dx,dz)+extension,top-bottom,
         thickness,thickness,color)


def funnel(root, zmin, zmax, radius, base, shoulder, top):
    plan = capsule(root, base, shoulder, zmin, zmax, radius, STEEL)
    rim = plan.copy()
    mid = (zmin+zmax)/2
    rim[:,0] = mid+(rim[:,0]-mid)*1.024
    rim[:,1] *= 1.06
    tiers(root, shoulder, shoulder+0.16, rim, EDGE)
    path = np.concatenate((rim[:,[1,0]], (rim[:,[1,0]]*[-1,1])[::-1]))
    path[:,0] *= .953
    path[:,1] = mid + (path[:,1]-mid)*.976
    for a,b in zip(path, np.roll(path,-1,axis=0)):
        edge_wall(root,a,b,shoulder+0.16,top,0.13,EDGE,extension=.045)


def upper_parts(root):
    # Main central casing and the broad shoulders flanking the raised bridge.
    tiers(root,4.10,6.85,[(-12.88,1.45),(-7.75,4.00),(-5.62,5.27),(2.90,5.43),
                          (9.20,1.65),(12.40,1.71),(18.1,5.62),(23.7,5.57),(27.2,5.55),(34.865,5.80)])
    tiers(root,6.84,9.24,[(-12.88,2.48),(-7.62,4.08),(-5.62,5.28),(2.95,5.43),
                          (5.70,3.64),(9.55,1.72),(12.40,1.76),(16.44,4.40),
                          (18.05,5.65),(24.68,5.56),(29.43,3.72)])
    tiers(root,9.22,10.76,[(13.82,2.00),(16.80,6.52),(24.45,6.39),(29.43,3.81)])
    tiers(root,6.84,7.11,[(28.90,4.0),(33.25,5.73),(34.865,5.80)], STEEL)
    # Conning tower, pilot house, exterior bridge wings, and their supports.
    rod(root,(0,9.15,27.56),1.44,(0,12.03,27.56),1.37)
    box(root,0,10.71,13.54,22.90,26.25,4.70)
    wings = [(22.86,2.54),(25.31,2.54),(26.08,6.16),(27.14,6.16),(28.93,2.36)]
    tiers(root,13.51,13.92,wings)
    tiers(root,13.91,15.61,[(23.70,2.05),(25.85,2.53),(28.96,2.30)])
    tiers(root,15.59,15.80,[(23.62,2.21),(25.85,2.66),(28.99,2.44)], EDGE)
    for sign in (-1,1):
        rod(root,(sign*4.56,10.65,26.87),.11,(sign*5.58,13.52,26.87),.10)
        path = [(sign*2.56,25.31),(sign*6.11,26.08),(sign*6.11,27.13),(sign*2.35,28.91)]
        for a,b in zip(path,path[1:]):
            edge_wall(root,a,b,13.91,14.55,0.13,STEEL,0.04)
    # Two separate oval funnels with open lips and solid casing seats.
    box(root,0,6.83,9.72,-9.78,-2.29,3.43)
    box(root,0,9.23,11.51,16.63,22.65,2.42)
    funnel(root,-9.16,-2.88,1.39,9.69,18.52,19.07)
    funnel(root,17.17,22.10,.98,11.49,18.58,19.10)
    tiers(root,9.22,12.77,[(.76,1.08),(1.1,1.81),(2.72,1.81),(3.08,1.24)])

    # Main tripod, spotting platform, and topmast. No standing rigging.
    rod(root,(0,6.79,13.28),.51,(0,30.09,13.59),.34)
    for sign in (-1,1):
        rod(root,(sign*4.91,6.72,17.83),.33,(sign*.28,26.42,13.73),.25)
    rod(root,(0,27.19,13.78),1.17,(0,27.34,13.78),1.17)
    tiers(root,30.05,30.27,[(12.05,1.46),(12.54,1.86),(14.66,1.86),(15.04,1.41)], EDGE)
    box(root,0,30.26,31.84,12.32,14.85,2.75)
    box(root,0,31.84,32.26,12.10,14.98,3.13,EDGE)
    rod(root,(0,31.15,12.22),.19,(0,51.04,11.89),.055)
    rod(root,(-5.0,30.03,12.40),.062,(5.0,30.03,12.40),.062)
    # Aft mast and lookout station.
    box(root,0,4.21,6.64,-33.93,-32.48,1.68)
    rod(root,(0,4.20,-34.83),.29,(0,15.05,-34.00),.22)
    for sign in (-1,1):
        rod(root,(sign*2.38,4.21,-36.65),.20,(sign*.17,14.55,-34.09),.145)
    box(root,0,9.03,9.16,-36.10,-33.91,4.73,EDGE)
    box(root,0,14.51,14.76,-35.68,-32.71,3.70,EDGE)
    box(root,0,14.75,16.41,-35.35,-32.91,2.76)
    box(root,0,16.42,16.79,-35.61,-32.73,3.10,EDGE)
    rod(root,(0,15.40,-32.78),.128,(0,29.40,-32.78),.038)

    # Plain structural foundations visible in the hull mesh.
    for x,y,z,r in ((-.045,7.08,35.83,4.36),(-.05,4.28,-19.68,4.30),
                     (-.05,4.37,-45.38,4.34),(-8.28,4.10,10.52,4.31),(8.28,4.10,10.52,4.31)):
        rod(root,(x,y,z),r,(x,y+1.04,z),r*.982,color=EDGE)


def build():
    hull, _, components = hull_and_groups()
    root = ET.Element('root')
    ship = ET.SubElement(root, 'ship', author='', description='Dreadnought | 15x OBJ | hull and superstructure rough build',
                         alwaysgeneratenewthumbnail='True', hornType='1', hornPitch='1', tracerCol='E53D4FFF')
    hull_count, fore_count, stations = hull_parts(ship, hull, components)
    upper_parts(ship)
    count = len(ship)
    print('Counts', hull_count, fore_count-hull_count, count-fore_count, count)
    assert count <= 500
    groups = ET.SubElement(ship, 'partGroups')
    for key, (name, a, b) in enumerate((('Hull', 1, hull_count), ('Forecastle', hull_count+1, fore_count),
                                        ('Superstructure', fore_count+1, count)), 1):
        ET.SubElement(groups,'group',name=name,hotkey=str(key),primary=str(a),ids=','.join(map(str,range(a,b+1))))
    ET.indent(root)
    ET.ElementTree(root).write(OUTPUT, encoding='utf-8', xml_declaration=True)
    np.savetxt(HERE / 'stations.txt', stations, fmt='%.8f', header='Longitudinal hull stations in metres; +Z bow')
    print('Stations',len(stations),np.round(stations,3))


if __name__ == '__main__':
    build()
