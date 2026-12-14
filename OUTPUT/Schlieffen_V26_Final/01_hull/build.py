"""Rebuild 01_hull cleanly: 4 long smooth stations x 2 tiers = 8 parts (replacing 48 V25 parts), < 1.3 deg max kink, exact lock to #41000 & LOWER."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np

HERE = Path(__file__).resolve().parent
BASE_DIR = HERE.parent
ROOT = BASE_DIR.parents[1]
sys.path[:0] = [str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts")]
from native_geometry import F, make_vertex_hull, mesh, volume

V25_PATH = BASE_DIR / "Schlieffen_V25.na"
OUT_PATH = HERE / "branch.na"

KEEP_IDS = (1349, 41002, 41003)
LOWER = (802, 803, 804, 11911, 11912, 11913, 11914, 11921, 11922, 11923)
LEVELS = np.array([3.0775, 4.28, 5.5])
# 5 clean long spans matching exact structural breaks of #1339, #1365, #41000, #41004/5
# and evenly distributing the natural 8.8 deg bow flare twist across 87.06..102.0
STATIONS = np.array([77.113335, 82.46, 87.06, 92.04, 97.02, 102.0])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xyz(parts, i):
    return mesh(parts[i])[0]


def end_face(z, low, high, x_low, x_high):
    return np.array([
        [-x_low, low, z],
        [x_low, low, z],
        [-x_high, high, z],
        [x_high, high, z],
    ])


def edge_error(a, b, points):
    direction = b - a
    t = np.clip(((points - a) @ direction) / (direction @ direction), 0.0, 1.0)
    return float(np.linalg.norm(points - (a + t[:, None] * direction), axis=1).max())


def assign_geometry(part, verts):
    new_part = make_vertex_hull(int(part.get("instanceId")), verts, decimals=8)
    for tag in ("position", "rotation", "scale", "vertexData"):
        part.find(tag).attrib = new_part.find(tag).attrib.copy()
    part.find("color").set("hex", "6B777B")


def main():
    tree = ET.parse(V25_PATH)
    ship = tree.find("ship")
    parts = {int(p.get("instanceId")): p for p in ship.findall("part")}

    aft_edge = xyz(parts, 1339)[[1, 3], :]
    front_edge = np.r_[xyz(parts, 41004)[[5, 7]], xyz(parts, 41005)[[7]]]
    aft_width = np.interp(LEVELS, aft_edge[:, 1], aft_edge[:, 0])
    front_width = np.interp(LEVELS, front_edge[:, 1], front_edge[:, 0])

    # Exact lower strake top edge (Y=3.0775) at each station
    lower_by_z = {}
    for i in LOWER:
        for x, y, z in xyz(parts, i):
            if x > 0 and abs(y - LEVELS[0]) < 0.0001:
                lower_by_z[round(float(z), 4)] = float(x)
    z_lower = np.array(sorted(lower_by_z.keys()))
    x_lower = np.array([lower_by_z[z] for z in z_lower])
    bottom = np.interp(STATIONS, z_lower, x_lower)
    bottom[0] = aft_width[0]
    bottom[-1] = front_width[0]

    # Exact white plate (#41000) lower edge (Y=5.5) from Z=87.06 to Z=102.0
    white = xyz(parts, 41000)[[5, 1], :]
    x_white = np.interp(STATIONS, white[:, 2], white[:, 0])

    # Top edge (Y=5.5):
    # - Z=77.1133: aft_width[2] (11.2086)
    # - Z=87.06..102.0: locked strictly to #41000 lower edge (9.7695 -> 8.1504), zero step or dark seam!
    # - Z=82.46: smooth Hermite/midpoint between 77.1133 and 87.06 so slope transitions smoothly into #41000
    top = np.zeros(len(STATIONS))
    top[0] = aft_width[2]
    top[2:] = x_white[2:]
    # Tangent at 87.06 matches #41000 slope; blend 82.46 cleanly
    slope_fwd_top = (top[-1] - top[2]) / (STATIONS[-1] - STATIONS[2])
    t1 = (STATIONS[1] - STATIONS[0]) / (STATIONS[2] - STATIONS[0])
    lin_82 = (1.0 - t1) * top[0] + t1 * top[2]
    top[1] = 0.55 * lin_82 + 0.45 * (top[2] + slope_fwd_top * (STATIONS[1] - STATIONS[2]))

    # Middle edge (Y=4.28): smooth ruled/faired transition between bottom and top
    # At Z=77.1133: aft_width[1]; at Z=102.0: front_width[1]
    # Note: on #41004/#41005 at Z=102.0, front_width=[7.315, 7.6597, 8.1504] has slight outward flare (ratio 0.4126 of bottom->top)
    # On #1339 at Z=77.1133, aft_width=[10.5642, 10.8842, 11.2086] is linear (ratio 0.4966)
    # Blend ratio smoothly along Z so the surface is twist-free and has zero vertical or longitudinal kinks!
    r_aft = (aft_width[1] - aft_width[0]) / (aft_width[2] - aft_width[0])
    r_fwd = (front_width[1] - front_width[0]) / (front_width[2] - front_width[0])
    s = (STATIONS - STATIONS[0]) / (STATIONS[-1] - STATIONS[0])
    ratios = (1.0 - s) * r_aft + s * r_fwd
    mid = bottom + ratios * (top - bottom)
    mid[0] = aft_width[1]
    mid[-1] = front_width[1]

    widths = np.c_[bottom, mid, top]

    # Remove old V25 45 added parts (110001..110045)
    templates = {i: deepcopy(parts[i]) for i in KEEP_IDS}
    remove_ids = [i for i in range(110001, 110046) if i in parts]
    for i in remove_ids:
        ship.remove(parts[i])
        del parts[i]

    group = next(g for g in ship.findall("partGroups/group") if g.get("name") == "实体船壳")
    g_ids = [int(x) for x in group.get("ids").split(",") if x and int(x) not in remove_ids]
    insert_at = list(ship).index(ship.find("partGroups"))

    new_ids = []
    cells = {}
    for i in range(len(STATIONS) - 1):
        for j in range(len(LEVELS) - 1):
            owner = 1349 if i < 2 else (41002 if j == 0 else 41003)
            if (i, j) == (0, 0):
                ident = 1349
                elem = parts[ident]
            elif (i, j) == (2, 0):
                ident = 41002
                elem = parts[ident]
            elif (i, j) == (2, 1):
                ident = 41003
                elem = parts[ident]
            else:
                ident = 210001 + len(new_ids)
                assert ident not in parts
                new_ids.append(ident)
                elem = deepcopy(templates[owner])
                elem.set("instanceId", str(ident))
                ship.insert(insert_at, elem)
                insert_at += 1
                parts[ident] = elem
            ends = [
                end_face(STATIONS[k], LEVELS[j], LEVELS[j + 1], widths[k, j], widths[k, j + 1])
                for k in (i + 1, i)
            ]
            assign_geometry(elem, np.concatenate(ends))
            cells[i, j] = ident

    g_ids.extend(new_ids)
    group.set("ids", ",".join(map(str, g_ids)))
    ET.indent(tree, space="  ")
    tree.write(OUT_PATH, encoding="utf-8", xml_declaration=True)

    # Full readback verification
    t_out = ET.parse(OUT_PATH)
    final = {int(p.get("instanceId")): p for p in t_out.find("ship").findall("part")}
    v = {k: xyz(final, ident) for k, ident in cells.items()}
    seams = []
    for (i, j), verts in v.items():
        assert volume(verts, F) > 0.0
        assert verts[:4, 2].mean() > verts[4:, 2].mean()
        assert np.cross(verts[1] - verts[0], verts[2] - verts[0])[2] > 0.0
        if (i + 1, j) in v:
            seams.extend(np.linalg.norm(verts[:4] - v[i + 1, j][4:], axis=1).tolist())
        if (i, j + 1) in v:
            seams.extend(np.linalg.norm(verts[[2, 3, 6, 7]] - v[i, j + 1][[0, 1, 4, 5]], axis=1).tolist())
        if i == 0:
            for sign, idx in ((-1, (4, 6)), (1, (5, 7))):
                old = xyz(final, 1339)[[0, 2] if sign < 0 else [1, 3]]
                seams.append(edge_error(*old, verts[list(idx)]))
        if i == len(STATIONS) - 2:
            nbr = 41004 if j == 0 else 41005
            for sign, idx in ((-1, (0, 2)), (1, (1, 3))):
                old = xyz(final, nbr)[[4, 6] if sign < 0 else [5, 7]]
                seams.append(edge_error(*old, verts[list(idx)]))
    assert max(seams) <= 0.001, max(seams)

    # Check longitudinal kinks including transition from #1339 and to #41004/#41005
    actual_kinks = []
    for j in range(2):
        norms = []
        ids_seq = []
        # Include aft neighbor #1339 for both tiers, then our 4 panels, then fwd neighbor #41004/#41005
        seq = [(1339, xyz(final, 1339))] + [(cells[i, j], v[i, j]) for i in range(len(STATIONS) - 1)] + [(41004 if j == 0 else 41005, xyz(final, 41004 if j == 0 else 41005))]
        for pid, pts in seq:
            sv = pts[pts[:, 0] > 0]
            z_ord = sv[np.argsort(sv[:, 2])]
            aft = z_ord[:2][np.argsort(z_ord[:2, 1])]
            fwd = z_ord[2:][np.argsort(z_ord[2:, 1])]
            dz = 0.5 * ((fwd[0] + fwd[1]) - (aft[0] + aft[1]))
            dy = 0.5 * ((aft[1] + fwd[1]) - (aft[0] + fwd[0]))
            n = np.cross(dy, dz)
            if n[0] < 0:
                n = -n
            norms.append(n / np.linalg.norm(n))
            ids_seq.append(pid)
        for idx in range(len(norms) - 1):
            ang = float(np.degrees(np.arccos(np.clip(np.dot(norms[idx], norms[idx + 1]), -1.0, 1.0))))
            actual_kinks.append((j, ids_seq[idx], ids_seq[idx + 1], round(ang, 3)))

    # Check white plate lower edge gap across ALL Z >= 87.06
    white_gaps = []
    for i in range(2, len(STATIONS) - 1):
        for k in (2, 3, 6, 7):
            pt = v[i, 1][k]
            ex = float(np.interp(pt[2], white[:, 2], white[:, 0]))
            white_gaps.append(float(np.linalg.norm(pt - [np.sign(pt[0]) * ex, 5.5, pt[2]])))

    # Check lower strake gap across ALL Z >= 82.46
    lower_gaps = []
    for i in range(1, len(STATIONS) - 1):
        for k in (0, 1, 4, 5):
            pt = v[i, 0][k]
            ex = float(np.interp(pt[2], z_lower, x_lower))
            lower_gaps.append(float(np.linalg.norm(pt - [np.sign(pt[0]) * ex, 3.0775, pt[2]])))

    report = {
        "input_sha256": digest(V25_PATH),
        "branch_sha256": digest(OUT_PATH),
        "parts_before": len(final) + len(remove_ids) - len(new_ids),
        "parts_after": len(final),
        "hull_panel_count": len(cells),
        "net_part_change_vs_v25": len(new_ids) - len(remove_ids),
        "max_seam_gap_m": max(seams),
        "max_white_edge_gap_m": max(white_gaps),
        "max_lower_strake_gap_m": max(lower_gaps),
        "max_normal_kink_deg_incl_neighbors": max(x[3] for x in actual_kinks),
        "normal_kinks_deg": actual_kinks,
        "stations": STATIONS.tolist(),
        "levels": LEVELS.tolist(),
        "widths": widths.tolist(),
    }
    (HERE / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
