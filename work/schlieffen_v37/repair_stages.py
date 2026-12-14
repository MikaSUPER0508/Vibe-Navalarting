import json
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import numpy as np
from shapely import Polygon, from_wkt, make_valid, set_precision
from shapely.ops import unary_union

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "schlieffen_v36"))
from decks import construct, cut, record_mesh
from repair import BLOCK, GROUP, ID, OBJ, check_forward, color, hash_bytes, make_child, ng, read, solid, verts
from check_inputs import distance_to_mesh
from interfaces import mesh_faces, seatings, survey_mesh
from survey import polygon_parts

SAVES = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
SOURCE = HERE / "input_final_marked.na"
PHASE1 = HERE / "01_platforms_and_bulwarks.na"
PHASE2 = HERE / "02_yellow_junction.na"
PHASE3 = HERE / "03_red_curve.na"
FINAL = HERE / "Schlieffen_V37.na"


def read_path(path):
    return read(path.read_bytes())


def groups(root):
    return {g.get("hotkey"): [int(i) for i in g.get("ids").split(",") if i]
            for g in root.findall(".//partGroups/group")}


class Revision:
    def __init__(self, path):
        self.raw = path.read_bytes()
        self.root, self.parts = read(self.raw)
        self.group = groups(self.root)
        self.edits = {}
        self.additions = {}
        self.membership = defaultdict(list)
        self.removed = set()
        self.next_id = max(self.parts) + 1
        self.details = {}

    def mesh(self, iid, value):
        self.edits[iid] = make_child(self.parts[iid], iid, value, color(self.parts[iid]))

    def add(self, part, membership=("0",), iid=None):
        iid = self.next_id if iid is None else iid
        while self.next_id <= iid:
            self.next_id += 1
        assert iid not in self.parts and iid not in self.additions
        part.set("instanceId", str(iid))
        self.additions[iid] = part
        for k in membership:
            self.membership[k].append(iid)
        return iid

    def platform(self, region, bottom, top, finish, armor=5):
        added = []
        for v in construct(region, bottom):
            v[[2, 3, 6, 7], 1] = top
            part = ng.make_vertex_hull(self.next_id, v, color=finish, armor=armor, decimals=8)
            added.append(self.add(part, ("0", "3")))
        return added

    def commit(self, path):
        eol = b"\r\n" if b"\r\n" in self.raw else b"\n"
        def xml(p):
            p.tail = None
            p.text = "\n      "
            for c in p:
                c.tail = "\n    " if c is p[-1] else "\n      "
            return b"    " + ET.tostring(p, encoding="utf-8").replace(b"\n", eol)
        def replace(match):
            i = int(ID.search(match[0])[1])
            if i in self.removed:
                return b""
            return xml(self.edits[i]) if i in self.edits else match[0]
        def group(match):
            key = re.search(rb'\bhotkey="(\d+)"', match[1])[1].decode()
            members = [str(i).encode() for i in self.group[key] if i not in self.removed]
            members.extend(str(i).encode() for i in self.membership[key])
            return match[1] + b",".join(members) + match[3]
        result = BLOCK.sub(replace, self.raw)
        if self.additions:
            k = result.index(b"    <partGroups")
            result = result[:k] + eol.join(xml(p) for p in self.additions.values()) + eol + result[k:]
        path.write_bytes(GROUP.sub(group, result))
        final_raw = path.read_bytes()
        previous, checked = ({int(ID.search(m[0])[1]): m[0] for m in BLOCK.finditer(data)}
                             for data in (self.raw, final_raw))
        root, parts = read(final_raw)
        assert len(checked) == len(parts) and set(parts) == (set(self.parts) - self.removed) | self.additions.keys()
        assert all(previous[i] == checked[i] for i in previous.keys() - self.edits.keys() - self.removed)
        for k, values in groups(root).items():
            assert values == [i for i in self.group[k] if i not in self.removed] + self.membership[k]
        for i, p in parts.items():
            if p.get("id") == "701":
                check_forward(i, *ng.mesh(p))
        self.details.update({"input_sha256": hash_bytes(self.raw), "output_sha256": hash_bytes(final_raw),
                             "count": len(parts), "changed": sorted(self.edits),
                             "added": sorted(self.additions), "removed": sorted(self.removed)})
        (HERE / (path.stem+"_check.json")).write_text(json.dumps(self.details, indent=2, ensure_ascii=False), encoding="utf-8")
        return parts


def best_vertex_gap(a, b):
    d = np.linalg.norm(a[:, None] - b[None, :], axis=2)
    return np.sort(d.min(axis=1))


def restore_tower(rev):
    _, ref = read_path(SAVES / "Schlieffen_V24.na")
    for i,j,edges in [(62049,62050,(62047,62051)), (62059,62060,(62057,62015))]:
        old = ref[i]
        v = verts(old)
        g = best_vertex_gap(v, verts(rev.parts[j]))
        assert g[3] < .001 and all(best_vertex_gap(v, verts(rev.parts[e]))[1] < .001 for e in edges)
        rev.add(ET.fromstring(ET.tostring(old)), iid=i)
    return {i: 1000 * float(best_vertex_gap(verts(ref[i]), verts(rev.parts[j]))[3])
            for i,j in [(62049,62050),(62059,62060)]}


def repair_base(rev):
    # Axial gap between the solid base and the end of the wood deck.
    upper = verts(rev.parts[270546])
    base = verts(rev.parts[270542])
    gap = float(upper[:, 2].max() - base[:, 2].max())
    assert .05 < gap < .065
    base[np.isclose(base[:, 2], base[:, 2].max(), atol=.00005), 2] = upper[:, 2].max()
    rev.mesh(270542, base)
    return gap


def current_floor(faces, q, y, tolerance=.001):
    return unary_union([f for surfaces in faces.values() for h, f in surfaces
                        if abs(h-y) < tolerance and q.intersects(f)])


def planar_part(geometry):
    candidate = make_valid(geometry)
    return unary_union([s for s in polygon_parts(candidate) if s.area > .000005])


def remove_rounding_slivers(geometry):
    # Polygon differences can leave hairline spurs between triangulated faces.
    needle = .00002
    return geometry.buffer(-needle, join_style="mitre").buffer(needle, join_style="mitre")


def platform_repairs(rev):
    raw_masks = json.loads((HERE / "Platform_Survey_WKT.json").read_text("utf-8"))
    shapes = {int(i): from_wkt(q[0]) for i, q in raw_masks.items()}
    geometry = survey_mesh(rev.parts)
    faces = mesh_faces(rev.parts, geometry)
    results = {}

    # This is a roof/walkway in the OBJ. Existing planks establish its
    # shipyard elevation; connect the exposed gap down to the solid roof.
    # The staircase footprint is kept open below the top tread.
    rear = shapes[156]
    holes = []
    for i in (260002, 260004):
        if i in geometry:
            t, lo, hi = geometry[i]
            tread = t[(t[:, :, 1].mean(axis=1) > 12.56) & (t[:, :, 1].mean(axis=1) < 12.762)]
            holes.extend(Polygon(x[:, [0,2]]) for x in tread)
    hatch = unary_union([p for p in holes if p.is_valid]).buffer(.035)
    target = planar_part(rear.difference(hatch))
    native = current_floor(faces, target, 12.778)
    raised = []
    for i, (t, lo, hi) in geometry.items():
        if lo[1] > 12.79 or hi[1] < 13.00 or not target.intersects(Polygon(
                [(lo[0],lo[2]), (hi[0],lo[2]), (hi[0],hi[2]), (lo[0],hi[2])])):
            continue
        if i in rev.parts and rev.parts[i].get("id") in ("0", "701"):
            raised.append(cut(t, 12.768))
    covered = unary_union([native, *raised])
    gap = planar_part(target.difference(covered)).simplify(.0002, preserve_topology=True)
    ids = rev.platform(gap, 12.578, 12.778, "786A5D")
    for i in ids:
        rev.additions[i].find("color").set("deckType", "Wooden")
    results["aft_upper_deck"] = (gap, ids, 12.778)

    # The four stock lobes already seat on this elevation. Only close the
    # remaining seam that separates the forward two from the centre floor.
    deck = shapes[224]
    built = current_floor(faces, deck, 18.334, .002)
    holes = deck.difference(built).intersection(
        Polygon([(-6.,17.90),(6.,17.90),(6.,18.095),(-6.,18.095)]))
    gap = unary_union([p for p in polygon_parts(holes) if p.area > .015])
    results["funnel_walkway_joint"] = (
        gap, rev.platform(remove_rounding_slivers(gap), 18.149, 18.334, "707B7F"), 18.334)

    # Compare native outer platforms with the source before closing the
    # tower deck rim. Keep the light tower's own deck, hatch and wall volume.
    bridge = shapes[267]
    existing = current_floor(faces, bridge, 27.778)
    # Two layers above the deck share the source wall perimeter. At the
    # bow end bridge the unsupported strip to the actual interior walls.
    inner = []
    for i in range(62015,62061):
        p = rev.parts.get(i, rev.additions.get(i))
        if p is not None:
            t, f = ng.mesh(p)
            inner.append(cut(t[f], 27.7776))
    wall = unary_union(inner)
    missing = bridge.difference(unary_union([existing, wall]))
    join = unary_union([p for p in polygon_parts(missing)
                        if p.area > .008 and p.intersects(existing.buffer(.001))
                        and p.intersects(wall.buffer(.035))]).simplify(.0002)
    results["tower_deck_perimeter"] = (
        join, rev.platform(remove_rounding_slivers(join), 27.579, 27.778, "6B777B"), 27.778)
    return results


def check_platforms(results, parts):
    faces = mesh_faces(parts, survey_mesh(parts))
    errors = {}
    for name, (target, ids, height) in results.items():
        if not ids:
            errors[name] = {"area_m2": 0, "parts": []}
            continue
        actual = unary_union([g for i in ids for h,g in faces[i] if abs(h-height)<1e-6])
        missed = target.difference(actual.buffer(.001))
        excess = actual.difference(target.buffer(.001))
        assert missed.area < 1e-5 and excess.area < 1e-5, (name, missed.area, excess.area)
        assert missed.buffer(-.0005).is_empty and excess.buffer(-.0005).is_empty
        errors[name] = {"area_m2": target.area, "parts": ids,
                        "uncovered_beyond_1mm_m2": missed.area,
                        "added_beyond_1mm_m2": excess.area}
    return errors


def first():
    r = Revision(SOURCE)
    walls = restore_tower(r)
    extension = repair_base(r)
    platforms = platform_repairs(r)
    parts = r.commit(PHASE1)
    r.details.update({
        "wall_to_existing_cap_max_mm": walls,
        "restored_tower_wall_ids": [62049, 62059],
        "forward_floor_base_extension_mm": 1000 * extension,
        "platform_verification": check_platforms(platforms, parts),
    })
    p = HERE/(PHASE1.stem+"_check.json")
    p.write_text(json.dumps(r.details, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(r.details, ensure_ascii=False, indent=2))


def memberships(rev, iid):
    return tuple(k for k, ids in rev.group.items() if iid in ids)


def seam_distance(a, b):
    return float(np.linalg.norm(a - b, axis=-1).max())


def half_profile(samples, heights):
    return np.c_[np.interp(heights, samples[:, 1], samples[:, 0]),
                 heights, np.full(len(heights), samples[0, 2])]


def second():
    r = Revision(PHASE1)
    blue, green, wood = 273759, 1268, 1269
    yellow = [273760, 273801, 273802]
    assert [color(r.parts[i]) for i in [blue, green, *yellow]] == [
        "0000FF", "00FF00", "FFFF00", "FFFF00", "FFFF00"]
    yellow_sample = np.vstack([verts(r.parts[yellow[0]])[5],
                               *[verts(r.parts[i])[7] for i in yellow]])
    previous = verts(r.parts[blue])
    intervals = [previous[1, 1], 3.6, 4.28, previous[3, 1], verts(r.parts[green])[3, 1]]
    bow = half_profile(yellow_sample, intervals)
    stern = half_profile(previous[[5, 7]], intervals[:4])
    r.mesh(blue, solid(stern, bow, 0))
    blue_ids = [blue]
    for j in (1, 2):
        p = make_child(r.parts[blue], r.next_id, solid(stern, bow, j), color(r.parts[blue]))
        blue_ids.append(r.add(p, memberships(r, blue)))
    v = verts(r.parts[green])
    v[:4, 0] = [-bow[3, 0], bow[3, 0], -bow[4, 0], bow[4, 0]]
    r.mesh(green, v)

    parts = r.commit(PHASE2)
    blue_parts = [verts(parts[i]) for i in blue_ids]
    new_green = verts(parts[green])
    errors = {
        "blue_to_yellow": max(seam_distance(w[:4], solid(stern, bow, j)[:4])
                              for j,w in enumerate(blue_parts)),
        "blue_to_green": seam_distance(blue_parts[-1][[2,3,6,7]], new_green[[0,1,4,5]]),
        "green_to_yellow": seam_distance(new_green[[1,3]], bow[3:]),
        "green_to_wood": seam_distance(new_green[[2,3,6,7]], verts(parts[wood])[[0,1,4,5]]),
        "blue_aft_to_unchanged_profile": max(
            seam_distance(w[4:], solid(stern, bow, j)[4:]) for j,w in enumerate(blue_parts)),
    }
    assert max(errors.values()) <= .001, errors
    r.details["joint_errors_mm"] = {name: 1000*d for name,d in errors.items()}
    (HERE/(PHASE2.stem+"_check.json")).write_text(
        json.dumps(r.details, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(r.details, ensure_ascii=False, indent=2))


RED = [273781, 273871, 273782, 273877, 273783, 273794, 273795,
       273887, 273796, 273893, 273797, 273899, 273798]
CAPS = [273878, 273880, 273882, 273884, 273888, 273890, 273894,
        273896, 273900, 273902, 273904, 273908, 273912]
ABOVE = [273784, 273788, 273789, 1419]
BELOW = [273867, 273870, 273873, 273876, 273879, 273881, 273883, 273886,
         273889, 273892, 273895, 273898, 273901, 273903, 273906, 273910]


def top_contact(part, z):
    v = verts(part)
    a,b = v[[5,1]]
    return a + (b-a) * ((z-a[2])/(b[2]-a[2]))


def side_normal(v, near_top):
    # Native 701 starboard triangles share the diagonal from 1 to 7.
    a,b,c = v[[1,7,3] if near_top else [7,1,5]]
    n = np.cross(b-a, c-a)
    return n/np.linalg.norm(n)


def panel_above(parts, z):
    return next(parts[i] for i in ABOVE if verts(parts[i])[1, 2] >= z-.00001)


def angle_between(a, b):
    return float(np.degrees(np.arccos(np.clip(np.dot(a,b), -1, 1))))


def third():
    from repair import load_reference, section, smoothstep, source
    r = Revision(PHASE2)
    refs = source(load_reference())
    assert all(color(r.parts[i]) == "FF0000" for i in RED)
    assert all(color(r.parts[i]) in ("FFFFFF", "E2E2E2") for i in CAPS)
    blocks = {i: verts(r.parts[i]).copy() for i in [*RED, 1418, 273907, 273911]}
    cap_by_block = {}
    for j in CAPS:
        v = verts(r.parts[j])
        gap, i = min((seam_distance(q[[2,3,6,7]], v[[0,1,4,5]]), k) for k,q in blocks.items())
        assert gap < .001 and i not in cap_by_block, (j, i, gap)
        blocks[i][[2,3,6,7]] = v[[2,3,6,7]]
        cap_by_block[i] = j
        r.removed.add(j)

    # The fixed neighboring 701 panels determine both sides of each seam.
    # Use a chamfer that approaches the upper wall's slope while the lower
    # edge and the straight, existing rim remain pinned.
    ids = {}
    stations = {}
    source_fit = {}
    for i in RED:
        for a,b in [(5,7), (1,3)]:
            p,q = blocks[i][[a,b]]
            z = round(float(p[2]), 5)
            if z in stations:
                continue
            above = verts(panel_above(r.parts, z))
            n = side_normal(above, False)
            top_grade = -n[1]/n[0]
            mid_y = 5.22
            lower_grade = (q[0]-p[0])/(q[1]-p[1])
            fade = smoothstep((z-87.06)/2.0)*smoothstep((106-z)/2.0)
            obj = section(refs, z, np.array([p[1], mid_y, 5.479]))
            obj_grade = (obj[-1]-obj[1])/(5.479-mid_y)
            desired = min(top_grade, max(lower_grade, min(top_grade*.9, obj_grade+.095)))
            grade = lower_grade+(desired-lower_grade)*fade
            mid = np.array([q[0]-grade*(q[1]-mid_y), mid_y, p[2]])
            assert p[0] < mid[0] < q[0]
            stations[z] = mid
            source_fit[z] = [float(obj_grade), float(grade)]
    for i, v in blocks.items():
        if i not in RED:
            r.mesh(i, v)
            ids[i] = [i]
            continue
        aft, front = [
            np.array([v[a], stations[round(float(v[a,2]), 5)], v[b]]) for a,b in [(5,7),(1,3)]]
        r.mesh(i, solid(aft, front, 0))
        p = make_child(r.parts[i], r.next_id, solid(aft, front, 1), color(r.parts[i]))
        ids[i] = [i, r.add(p, memberships(r, i))]

    parts = r.commit(PHASE3)
    upper_and_lower = []
    cross = []
    folds = []
    previous = verts(parts[273865])[:4]
    for i,j in zip(blocks, BELOW, strict=True):
        first, last = verts(parts[ids[i][0]]), verts(parts[ids[i][-1]])
        lower = verts(parts[j])
        upper_and_lower.append(seam_distance(first[[0,1,4,5]], lower[[2,3,6,7]]))
        above = panel_above(parts, last[[1,5], 2].mean())
        for x in last[[3,7]]:
            upper_and_lower.append(seam_distance(x, top_contact(above, x[2])))
        if i in RED:
            cross.append(seam_distance(first[[2,3,6,7]], last[[0,1,4,5]]))
            cap = cap_by_block.get(i, i)
            target_n = side_normal(verts(above), False)
            folds.append({
                "id": i,
                "old_vs_upper_deg": angle_between(side_normal(verts(r.parts[cap]), True), target_n),
                "new_vs_upper_deg": angle_between(side_normal(last, True), target_n),
                "turn_at_internal_join_deg": angle_between(side_normal(first, True), side_normal(last, False)),
            })
        combined = np.vstack((first[[0,1]],last[[2,3]],first[[4,5]],last[[6,7]]))
        cross.append(seam_distance(combined[4:], previous))
        previous = combined[:4]
    cross.append(seam_distance(previous, verts(parts[1426])[4:]))
    for aft, fore in zip(RED, RED[1:]):
        cross.append(seam_distance(verts(parts[aft])[:4], verts(parts[fore])[4:]))
    for i, j in [(RED[0],273865), (RED[-1],1418)]:
        use_aft = j == 273865
        v = verts(parts[i])
        p = v[7 if use_aft else 3]
        a,b = verts(parts[j])[[1,3] if use_aft else [5,7]]
        cross.append(seam_distance(p, a+(b-a)*((p[1]-a[1])/(b[1]-a[1]))))
    assert max(upper_and_lower+cross) <= .001, (max(upper_and_lower),max(cross))
    r.details.update({
        "removed_caps_to_supports": {cap:i for i,cap in cap_by_block.items()},
        "max_top_or_bottom_seam_mm": 1000*max(upper_and_lower),
        "max_longitudinal_and_chamfer_seam_mm": 1000*max(cross),
        "median_old_upper_fold_deg": float(np.median([x["old_vs_upper_deg"] for x in folds])),
        "median_new_upper_fold_deg": float(np.median([x["new_vs_upper_deg"] for x in folds])),
        "folds": folds,
        "obj_and_adjusted_chamfer_grades": source_fit,
    })
    (HERE/(PHASE3.stem+"_check.json")).write_text(
        json.dumps(r.details, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in r.details.items() if k not in
                      ["obj_and_adjusted_chamfer_grades", "folds"]}, ensure_ascii=False, indent=2))


def ring_joint(parts, ring):
    return max(best_vertex_gap(verts(parts[i]), verts(parts[j]))[3]
               for i,j in zip(ring, [*ring[1:],ring[0]], strict=True))


def fourth():
    r = Revision(PHASE3)
    archive = SAVES / "Schlieffen_V26.na"
    old_root, old = read_path(archive)
    _, converted = read_path(SAVES / "Schlieffen_V27.na")
    old_groups = groups(old_root)
    funnels = [(270070, list(range(43000,43020)), list(range(250001,250029,2)), range(43020,43032)),
               (270071, list(range(43172,43192)), list(range(250043,250071,2)), range(43192,43204))]
    for replacement, body, shoulder, straps in funnels:
        assert r.parts[replacement].get("id") == converted[replacement].get("id") == "1669"
        r.removed.add(replacement)
        for i in [*body, *shoulder]:
            assert old[i].get("id") == "701" and i not in converted
            r.add(ET.fromstring(ET.tostring(old[i])),
                  [k for k, group in old_groups.items() if i in group], iid=i)
        for i in straps:
            # These original straps were scaled down in V27 to hug the
            # replacement. On the original shell, refit just the transform.
            p = ET.fromstring(ET.tostring(r.parts[i]))
            assert p.get("id") == old[i].get("id") == converted[i].get("id") in ("1515", "1530")
            for tag in ("position", "rotation", "scale"):
                p.find(tag).attrib.update(old[i].find(tag).attrib)
            r.edits[i] = p

    parts = r.commit(FINAL)
    readback = {}
    for former, body, shoulder, straps in funnels:
        exact = max(seam_distance(verts(parts[i]), verts(old[i])) for i in body + shoulder)
        side = ring_joint(parts, body)
        rim = ring_joint(parts, shoulder)
        liner = [i+1 for i in shoulder]
        inner = ring_joint(parts, liner)
        shoulder_contacts = []
        for i,j in zip(shoulder, liner, strict=True):
            sloped = verts(parts[i])
            upright = verts(parts[j])
            pts = sloped[np.isclose(sloped[:,1], 23.4165), :]
            assert len(pts) == 2
            shoulder_contacts.append(best_vertex_gap(pts[:,[0,2]], upright[:,[0,2]])[1])
        assert former not in parts and max(exact, side, rim, inner, *shoulder_contacts) < .001
        assert all(parts[i].find(tag).attrib == old[i].find(tag).attrib for i in straps
                   for tag in ("position", "rotation", "scale"))
        y = 24.34
        opening = unary_union([cut(verts(parts[i])[ng.mesh(parts[i])[1]], y) for i in liner])
        central_holes = [Polygon(ring).area for p in polygon_parts(opening) for ring in p.interiors]
        assert central_holes and max(central_holes) > 25
        readback[former] = {
            "restored_body_parts": body,
            "restored_shoulders": shoulder,
            "refitted_strap_parts": list(straps),
            "max_world_delta_from_v26_mm": 1000*exact,
            "max_ring_seams_mm": 1000*max(side,rim,inner),
            "shoulder_to_liner_max_mm": 1000*max(shoulder_contacts),
            "open_liner_cross_section_m2": max(central_holes),
        }
    r.details.update({
        "archive_file": str(archive),
        "archive_sha256": hash_bytes(archive.read_bytes()),
        "source_obj": str(OBJ),
        "source_obj_sha256": hash_bytes(OBJ.read_bytes()),
        "source_obj_to_save": {"scale": 15, "translation": [0,0,0], "forward_axis": "+Z"},
        "funnel_details": readback,
        "checked_forward_701": sum(p.get("id") == "701" for p in parts.values()),
        "game_load_verified": False,
    })
    (HERE/(FINAL.stem+"_check.json")).write_text(
        json.dumps(r.details, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k:v for k,v in r.details.items() if k not in
                      ["removed", "added", "changed", "funnel_details"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    {"1": first, "2": second, "3": third, "4": fourth}[sys.argv[1] if len(sys.argv) > 1 else "1"]()
