"""Merge six V25 increments and verify their serialized V26 geometry."""
from collections import Counter
import csv
from pathlib import Path
import argparse
import json
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(Path.home()/".codex/skills/navalart-native-shipwright/scripts"))
from audit_na import load_model, member_ids, signature
from native_geometry import mesh, volume

BRANCHES = ("01_hull", "02_bow", "03_forward", "04_tower", "05_funnels", "06_aft")
INPUT_HASH = "2de0fe1b9f79af754eea02dba976727074968f3e3ed046dea4f3e78195570e90"
PRIOR = HERE.parent/"Schlieffen_V24_Repairs"
HEX_EDGES = np.array([(0,1),(1,3),(3,2),(2,0),(4,5),(5,7),(7,6),(6,4),
                      (0,4),(1,5),(2,6),(3,7)])


def memberships(model):
    return {g.get("hotkey"): member_ids(g.get("ids", "")) for g in model.groups}


def primaries(model):
    return {g.get("hotkey"): int(g.get("primary")) for g in model.groups}


def compare_parts(old, new):
    common = old.keys() & new.keys()
    return {
        "added": sorted(new.keys() - old.keys()),
        "removed": sorted(old.keys() - new.keys()),
        "changed": sorted(i for i in common if signature(old[i]) != signature(new[i])),
    }


def check_geometry(model, rebuilt):
    counts = Counter()
    minimum = float("inf")
    minimum_volume = float("inf")
    minimum_edge = float("inf")
    minimum_altitude = float("inf")
    for instance, part in model.parts.items():
        kind = part.get("id")
        if kind not in ("701", "0"):
            continue
        v, f = mesh(part)
        if kind == "701":
            counts["701"] += 1
            front = float(v[:4, 2].mean() - v[4:, 2].mean())
            a, b, c = v[f[:2]].transpose((1, 0, 2))
            normals = np.cross(b-a, c-a)
            if float(np.prod([float(part.find("scale").get(k)) for k in "xyz"])) < 0:
                normals = -normals
            if front <= 0 or normals[:,2].sum() <= 0 or normals[:,2].min() < -1e-10:
                raise ValueError(("ABCD orientation", instance, front, normals[:,2].tolist()))
            minimum = min(front, minimum)
        if instance in rebuilt:
            signed = volume(v, f)
            oriented = signed * np.sign(np.prod([float(part.find("scale").get(k)) for k in "xyz"]))
            if oriented <= 1e-12:
                raise ValueError(("world mesh volume", instance, kind, signed))
            minimum_volume = min(oriented, minimum_volume)
            counts["rebuilt_native_mesh"] += 1
            if kind == "701":
                vv = v[HEX_EDGES]
                edges = np.linalg.norm(vv[:,0]-vv[:,1],axis=1)
                triangles = v[f]
                lengths = np.linalg.norm(triangles - np.roll(triangles,1,axis=1),axis=2)
                twice_area = np.linalg.norm(np.cross(triangles[:,1]-triangles[:,0],
                                                     triangles[:,2]-triangles[:,0]),axis=1)
                altitudes = twice_area/np.maximum(lengths.max(1),1.e-30)
                if float(edges.min()) < .001 or float(altitudes.min()) < 1.e-7:
                    raise ValueError(("short 701 edge or degenerate face",instance,
                                      float(edges.min()),float(altitudes.min())))
                minimum_edge = min(minimum_edge,float(edges.min()))
                minimum_altitude = min(minimum_altitude,float(altitudes.min()))
                counts["rebuilt_701"] += 1
    return {"counts":counts, "min_abcd_front_m":minimum, "min_rebuilt_volume_m3":minimum_volume,
            "rebuilt_701_edges_under_1mm":0, "rebuilt_701_min_edge_m":minimum_edge,
            "rebuilt_701_zero_area_faces":0, "rebuilt_701_min_face_altitude_m":minimum_altitude}


def assemble(branch_names, destination):
    base = load_model(HERE/"input.na")
    assert base.report["sha256"] == INPUT_HASH
    baseline_members = memberships(base)
    baseline_primary = primaries(base)
    combined = base.parts.copy()
    groups = {k:set(ids) for k, ids in baseline_members.items()}
    primary = baseline_primary.copy()
    edited, group_edited, primary_edited = {}, {}, {}
    mapping = {}
    branch_models = {}
    branch_evidence = {}
    for name in branch_names:
        branch = load_model(HERE/name/"branch.na")
        if not branch.report["passed"]:
            raise ValueError((name, branch.report["errors"]))
        branch_models[name] = branch
        evidence_file = HERE/name/"report.json"
        if evidence_file.exists():
            evidence = json.loads(evidence_file.read_text("utf-8-sig"))
            branch_evidence[name] = {"branch_sha256":branch.report["sha256"], "measurements":evidence}
        delta = compare_parts(base.parts, branch.parts)
        for action, ids in delta.items():
            for i in ids:
                if i in edited:
                    raise ValueError(("part collision", i, edited[i], name))
                edited[i] = name
                if action == "removed":
                    del combined[i]
                else:
                    combined[i] = branch.parts[i]
        for key, members in memberships(branch).items():
            if key not in groups:
                raise ValueError(("new group hotkey", name, key))
            before = set(baseline_members[key])
            after = set(members)
            for i in before ^ after:
                if (key, i) in group_edited:
                    raise ValueError(("group collision", key, i, name))
                group_edited[key, i] = name
                if i in after:
                    groups[key].add(i)
                else:
                    groups[key].remove(i)
        for key, i in primaries(branch).items():
            if i != baseline_primary[key]:
                if key in primary_edited:
                    raise ValueError(("primary collision", key, name))
                primary_edited[key] = name
                primary[key] = i
        mapping[name] = delta
    if len(combined) > 5000:
        raise ValueError(("parts exceed 5000", len(combined)))
    ship = base.ship
    insert_at = next(i for i, child in enumerate(ship) if child.tag != "part")
    for part in list(ship)[:insert_at]:
        ship.remove(part)
    for index, part in enumerate(combined.values()):
        ship.insert(index, part)
    for g in base.groups:
        k = g.get("hotkey")
        if not groups[k] <= combined.keys() or primary[k] not in groups[k]:
            raise ValueError(("invalid group", k))
        original = baseline_members[k]
        ids = [i for i in original if i in groups[k]]
        ids.extend(sorted(groups[k] - set(original)))
        g.set("ids", ",".join(map(str, ids)))
        g.set("primary", str(primary[k]))
    if len(branch_names) == len(BRANCHES):
        ship.set("description", "施里芬 V26 · 船壳、导缆与上层建筑返工")
    ET.indent(base.tree, space="  ")
    ET.ElementTree(base.tree).write(destination, encoding="utf-8", xml_declaration=True)
    done = load_model(destination)
    if not done.report["passed"] or done.report["part_reference_warnings"]:
        raise ValueError(done.report)
    rebuilt = {i for delta in mapping.values() for kind in ("added","changed") for i in delta[kind]}
    changed_types = {i for i in rebuilt
                     if i not in base.parts or base.parts[i].get("id") != done.parts[i].get("id")}
    catalog = HERE.parents[1]/"Navalart_Stock_Construction_Parts.csv"
    with catalog.open(encoding="utf-8-sig", newline="") as stream:
        original_part_ids = {row[0] for row in csv.reader(stream) if row}
    selected_types = Counter(done.parts[i].get("id") for i in changed_types)
    if not selected_types.keys() <= original_part_ids:
        raise ValueError(("unexpected non-construction part types", selected_types))
    actual_delta = compare_parts(base.parts, done.parts)
    for action, ids in actual_delta.items():
        assert set(ids) == {i for delta in mapping.values() for i in delta[action]}
    for name, delta in mapping.items():
        for i in delta["added"]+delta["changed"]:
            assert signature(done.parts[i]) == signature(branch_models[name].parts[i]), (name,i)
    tower_reference = json.loads((PRIOR/"04_tower/report.json").read_text("utf-8"))
    protection = {"white_hull_above_marked_band":[1365,41000,41001],
                  "native_tower_brackets":sorted(map(int,tower_reference["brackets"]))}
    for section, ids in protection.items():
        for i in ids:
            assert signature(done.parts[i]) == signature(base.parts[i]), (section,i)
    change_counts = {}
    for name, delta in mapping.items():
        counts = {action:len(ids) for action,ids in delta.items()}
        counts["net"] = counts["added"]-counts["removed"]
        counts["added_changed_physics"] = dict(Counter(
            "ignored" if done.parts[i].get("ignorePhysics","").lower() == "true" else "enabled"
            for i in delta["added"]+delta["changed"]))
        change_counts[name] = counts
    verification = {
        "source": {"zip": "E:/\u6d77\u519b\u7d20\u6750/\u6a21\u578b/\u65bd\u91cc\u82ac.zip",
                   "zip_sha256": "976ec3775bd81e4b2c2c1e716eb013504d05698cfe49297202010b37ccfb4f04",
                   "obj_sha256": "35d78403b8a5f5937979eee6877ac2a10c99d017b4e9202c2ddc6428a4d4e46d",
                   "world_transform": "OBJ XYZ * 15, no translation; X starboard, Y up, Z bow"},
        "input_sha256": INPUT_HASH, "input_parts": len(base.parts),
        "result": done.report,
        "geometry": check_geometry(done, rebuilt),
        "added_and_replacement_native_types": selected_types,
        "changes": mapping,
        "change_counts": change_counts,
        "protected_from_input": protection,
        "measurements_from_verified_branch_xml": branch_evidence,
    }
    destination.with_suffix(".verification.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Parts", len(base.parts), "->", len(done.parts), done.report["sha256"])
    for name, delta in mapping.items():
        print(name, {k:len(v) for k,v in delta.items()})
    print(verification["geometry"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--branches", nargs="+", choices=BRANCHES, default=BRANCHES)
    parser.add_argument("--out", type=Path, default=HERE/"Schlieffen_V26.na")
    args = parser.parse_args()
    assemble(args.branches, args.out)

