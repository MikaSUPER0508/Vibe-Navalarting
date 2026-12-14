from pathlib import Path
import json
import math
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parent


def js_div(a, b):
    if b != 0:
        return a / b
    if a == 0:
        return math.nan
    return math.copysign(math.inf, a)


def wire_formula(a, b):
    # Reconstructed from makeWire in the embedded JavaScript, without executing that script.
    dx, dy, dz = [b[i] - a[i] for i in range(3)]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    yaw = math.degrees(math.atan(js_div(dx, dz)))
    slope = math.atan(js_div(abs(dy), math.sqrt(dx * dx + dz * dz)))
    if dx == 0:
        pitch = (1 if dy * dz < 0 else -1) * slope
    elif dz == 0:
        pitch = (1 if dx * dy < 0 else -1) * slope
    elif dx * dy > 0:
        pitch = (1 if dx * dz < 0 else -1) * slope
    else:
        pitch = (1 if dy * dz < 0 else -1) * slope
    pitch = math.degrees(pitch)
    # adjustableHullObject uses x || 0 and y || 0, converting NaN to zero.
    if math.isnan(pitch):
        pitch = 0
    if math.isnan(yaw):
        yaw = 0
    return [sum(x) / 2 for x in zip(a, b)], length, pitch, yaw


def actual_endpoints(center, length, pitch, yaw):
    # Independent reconstruction using the project's Unity ZXY convention and a local Z rod.
    p, y = math.radians(pitch), math.radians(yaw)
    axis = [math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p)]
    return [[center[i] + sign * length / 2 * axis[i] for i in range(3)] for sign in [-1, 1]]


def wire_case(a, b):
    center, length, pitch, yaw = wire_formula(a, b)
    ends = actual_endpoints(center, length, pitch, yaw)
    err = min(max(math.dist(ends[i], [a, b][i]) for i in [0, 1]),
              max(math.dist(ends[1 - i], [a, b][i]) for i in [0, 1]))
    return dict(a=a, b=b, center=center, length=length, pitch=pitch, yaw=yaw, native_endpoints=ends,
                best_endpoint_pair_max_error=err)


def ring_case(n, radius, thickness, height):
    alpha = math.pi / n
    k = radius * (1 + math.cos(alpha)) / 2
    inner_r = (k - thickness) / math.cos(alpha)
    outer_r = (k + thickness) / math.cos(alpha)
    fw = 2 * inner_r * math.sin(alpha)
    bw = 2 * outer_r * math.sin(alpha)
    vertices = []
    for j in range(n):
        theta = (j + 0.5) * 2 * alpha
        yaw = math.pi + theta
        center = [k * math.sin(theta), 0, k * math.cos(theta)]
        for lz, width in [(thickness, fw), (-thickness, bw)]:
            for lx in [-width / 2, width / 2]:
                for ly in [-height / 2, height / 2]:
                    vertices.append([center[0] + math.cos(yaw) * lx + math.sin(yaw) * lz,
                                     ly, center[2] - math.sin(yaw) * lx + math.cos(yaw) * lz])
    actual = [max(v[i] for v in vertices) - min(v[i] for v in vertices) for i in range(3)]
    return dict(n=n, radius=radius, thickness_input=thickness, height=height, radial_plate_length=2 * thickness,
                center_apothem=k, inner_corner_radius=inner_r, outer_corner_radius=outer_r,
                front_width=fw, back_width=bw, declared_bounds=[2 * (radius + thickness), height, 2 * (radius + thickness)],
                actual_bounds=actual)


def main():
    cases = [wire_case([0, 0, 0], b) for b in [[3, 4, 0], [-3, 4, 0], [3, 4, 5], [-3, 4, 5], [3, 4, -5], [-3, 4, -5], [0, 4, 0]]]
    r = dict(method="Static formula reconstruction plus independent native transform; neither executable was launched.",
             wires=cases, ring=ring_case(24, 2, 0.5, 1), ring_limit=ring_case(24, 2, 2, 1))
    d, t = 4, 0.1
    chord = d * math.sin(math.pi / 24)
    r["calculator_ring_example"] = dict(diameter=d, thickness=t, side_count=24, output_segment_count=12,
                                         chord_length=chord, center_radius=d / 2 * math.cos(math.pi / 24) - t / 2)
    p = next((BASE.parent / "st_vincent_rails_13_3_20261115").glob("HMS*.na"))
    ship = ET.parse(p).getroot().find("ship")
    r["project_schema"] = dict(source=str(p), parts=len(ship.findall("part")),
                               nonpart_ship_children=[dict(tag=e.tag, attrs=e.attrib) for e in ship if e.tag != "part"])
    (BASE / "math_verification.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
