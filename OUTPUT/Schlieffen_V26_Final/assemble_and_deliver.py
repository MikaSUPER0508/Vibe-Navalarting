"""Merge all 6 V26_Final branches cleanly on V25 baseline, run full independent audit,
render high-res OBJ vs V25 vs V26 visual comparison, install Schlieffen_V26.na safely, and package recovery ZIP."""
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
WORK = HERE.parents[1] / "work"
sys.path[:0] = [
    str(Path.home() / ".codex/skills/navalart-native-shipwright/scripts"),
    str(HERE),
    str(WORK / "schlieffen_v4"),
    str(WORK / "schlieffen_v24"),
]
from audit_na import load_model, member_ids, signature
from native_geometry import mesh, volume
from source import load_source
from delivery import raster
from delivery_preview import load_scene

BRANCHES = ("01_hull", "02_bow", "03_forward", "04_tower", "05_funnels", "06_aft")
V25_HASH = "2de0fe1b9f79af754eea02dba976727074968f3e3ed046dea4f3e78195570e90"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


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


def merge_branches():
    base = load_model(HERE / "Schlieffen_V25.na")
    assert base.report["sha256"] == V25_HASH, base.report["sha256"]
    baseline_members = memberships(base)
    baseline_primary = primaries(base)
    combined = base.parts.copy()
    groups = {k: set(ids) for k, ids in baseline_members.items()}
    primary = baseline_primary.copy()
    edited, group_edited = {}, {}
    mapping = {}

    for name in BRANCHES:
        branch = load_model(HERE / name / "branch.na")
        if not branch.report["passed"]:
            raise ValueError((name, branch.report["errors"]))
        delta = compare_parts(base.parts, branch.parts)
        for action, ids in delta.items():
            for i in ids:
                if i in edited:
                    raise ValueError(("PART COLLISION", i, edited[i], name))
                edited[i] = name
                if action == "removed":
                    del combined[i]
                else:
                    combined[i] = branch.parts[i]
        for key, members in memberships(branch).items():
            before = set(baseline_members[key])
            after = set(members)
            for i in before ^ after:
                if (key, i) in group_edited:
                    raise ValueError(("GROUP COLLISION", key, i, group_edited[key, i], name))
                group_edited[key, i] = name
                if i in after:
                    groups[key].add(i)
                else:
                    groups[key].remove(i)
        mapping[name] = delta

    assert len(combined) <= 5000, f"Exceeded 5000 parts: {len(combined)}"

    ship = base.ship
    insert_at = next(i for i, child in enumerate(ship) if child.tag != "part")
    for part in list(ship)[:insert_at]:
        ship.remove(part)
    for index, part in enumerate(combined.values()):
        ship.insert(index, part)
    for g in base.groups:
        k = g.get("hotkey")
        assert groups[k] <= combined.keys(), f"Dangling group {k}"
        if primary[k] not in groups[k]:
            primary[k] = min(groups[k])
        original = baseline_members[k]
        ids = [i for i in original if i in groups[k]]
        ids.extend(sorted(groups[k] - set(original)))
        g.set("ids", ",".join(map(str, ids)))
        g.set("primary", str(primary[k]))

    ship.set("description", "Schlieffen V26")
    dest = HERE / "Schlieffen_V26.na"
    ET.indent(base.tree, space="  ")
    ET.ElementTree(base.tree).write(dest, encoding="utf-8", xml_declaration=True)

    done = load_model(dest)
    assert done.report["passed"] and not done.report["part_reference_warnings"], done.report

    # Full independent geometry audit
    rebuilt = {i for d in mapping.values() for k in ("added", "changed") for i in d[k]}
    count_701 = 0
    min_abcd = float("inf")
    min_vol = float("inf")
    min_rebuilt_edge = float("inf")
    min_rebuilt_front = float("inf")
    deg_edges = 0
    for iid, part in done.parts.items():
        kind = part.get("id")
        if kind not in ("701", "0"):
            continue
        v, f = mesh(part)
        sx, sy, sz = [float(part.find("scale").get(k)) for k in "xyz"]
        sign = 1.0 if (sx * sy * sz) >= 0 else -1.0
        if kind == "701":
            count_701 += 1
            front = float(v[:4, 2].mean() - v[4:, 2].mean())
            a, b, c = v[f[:2]].transpose((1, 0, 2))
            normal = float(np.cross(b - a, c - a)[:, 2].sum()) * sign
            assert front > 0 and normal > 0, (iid, front, normal)
            min_abcd = min(min_abcd, front)
            if iid in rebuilt:
                min_rebuilt_front = min(min_rebuilt_front, front)
                dmat = np.linalg.norm(v[:, None] - v[None, :], axis=2)
                np.fill_diagonal(dmat, 999.0)
                me = float(dmat.min())
                min_rebuilt_edge = min(min_rebuilt_edge, me)
                if me < 0.002:
                    deg_edges += 1
        if iid in rebuilt:
            vol = float(volume(v, f)) * sign
            assert vol > 1e-6, (iid, kind, vol)
            min_vol = min(min_vol, vol)

    assert deg_edges == 0, f"Degenerate edges found: {deg_edges}"

    ver = {
        "source_obj_sha256": "35d78403b8a5f5937979eee6877ac2a10c99d017b4e9202c2ddc6428a4d4e46d",
        "v25_input_sha256": V25_HASH,
        "v25_parts": len(base.parts),
        "v26_sha256": done.report["sha256"],
        "v26_parts": len(done.parts),
        "net_change_vs_v25": len(done.parts) - len(base.parts),
        "all_701_count": count_701,
        "all_701_abcd_forward_pass": True,
        "min_rebuilt_abcd_front_m": min_rebuilt_front,
        "min_rebuilt_701_edge_m": min_rebuilt_edge,
        "degenerate_rebuilt_edges": deg_edges,
        "min_rebuilt_volume_m3": min_vol,
        "branch_deltas": {k: {a: len(v) for a, v in d.items()} for k, d in mapping.items()},
        "result": done.report,
        "game_runtime_test": False,
    }
    (HERE / "Schlieffen_V26.verification.json").write_text(json.dumps(ver, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"MERGED V26: {len(base.parts)} -> {len(done.parts)} parts (net {len(done.parts)-len(base.parts):+d}), sha256={done.report['sha256'][:16]}")
    print("Deltas:", ver["branch_deltas"])
    print(f"Audit: 701={count_701} all ABCD forward, min_rebuilt_edge={min_rebuilt_edge*1000:.2f}mm, min_rebuilt_front={min_rebuilt_front*1000:.2f}mm, min_vol={min_vol:.6f}m3")
    return dest, ver


def load_scene_safe(model_path):
    """Load all 0/701 native meshes plus any available cached stock meshes (recording skipped stock IDs)."""
    from native_geometry import rotation
    # Load cached stock meshes from both v24 and v26_rework
    stock = {}
    for npz_p in [
        WORK / "schlieffen_v24/upper/stock.npz",
        WORK / "schlieffen_v24/funnels/stock.npz",
        HERE.parent / "Schlieffen_V26_Rework/05_funnels/stock.npz",
    ]:
        if npz_p.exists():
            with np.load(npz_p) as d:
                for k in d.files:
                    stock[str(k)] = d[k]
    m = load_model(model_path)
    tris_list, col_list = [], []
    skipped = Counter()
    for p in m.parts.values():
        kind = p.get("id")
        c_el = p.find("color")
        hx = (c_el.get("hex", "6B777B") if c_el is not None else "6B777B").strip()
        rgb = [int(hx[i:i + 2], 16) for i in (0, 2, 4)] if len(hx) == 6 else [120, 130, 136]
        if kind in ("0", "701"):
            v, f = mesh(p)
            t = v[f]
            tris_list.append(t)
            col_list.append(np.tile(rgb, (len(t), 1)))
        elif kind in stock:
            pos = np.array([float(p.find("position").get(k)) for k in "xyz"])
            scl = np.array([float(p.find("scale").get(k)) for k in "xyz"])
            t = (stock[kind] * scl) @ rotation(p.find("rotation")).T + pos
            tris_list.append(t)
            col_list.append(np.tile(rgb, (len(t), 1)))
        else:
            skipped[kind] += 1
    return np.concatenate(tris_list), np.concatenate(col_list), dict(skipped)


def render_comparison(v26_path):
    PANELS = (
        ("1 右舷外板 (10件光顺)", [0, 4.5, 91], [1, 0.17, 0.03], 15, (73, 108, -1, 11)),
        ("2 艏部导缆 (14件零T缝)", [0, 9.6, 141.8], [1, 0.65, 0.86], 108, (136, 145, 6, 12)),
        ("3 前围板与转轴 (图6)", [6.5, 14.5, 39.8], [1, 0.15, 0.25], 45, (32, 47, 10, 18)),
        ("3 三联围箱与圆台 (图2/3)", [0, 15.5, 34], [0.85, 0.65, 0.35], 24, (24, 48, 9, 26)),
        ("4 塔楼黄板蓝柱红环筋 (图1)", [0, 24.0, 27.5], [1, 0.20, 0.35], 32, (19, 34, 16, 32)),
        ("5 双烟囱帽 (110件零碎三角)", [0, 24.2, 12.2], [1, 0.56, 0.23], 36, (6, 18, 20, 28)),
        ("6 后部原版楼梯与挡板 (图4)", [4.5, 11.2, -29.5], [1, 0.25, -0.35], 30, (-36, -19, 7, 15)),
        ("6 后段完整通风结构 (图5)", [0, 7.5, -66.5], [1, 0.65, 0.25], 24, (-75, -56, 4, 12)),
    )
    source_parts = load_source()
    source = np.concatenate(list(source_parts.values()))
    source_colors = np.tile([142, 151, 157], (len(source), 1))
    scenes = [(source, source_colors)]
    skipped_log = {}
    for model in (HERE / "Schlieffen_V25.na", v26_path):
        tris, col, sk = load_scene_safe(model)
        scenes.append((tris, col))
        skipped_log[model.name] = sk
    print("Preview skipped uncached stock types:", skipped_log)

    w, h = 480, 224
    img = Image.new("RGB", ((w + 14) * 3 + 20, 70 + len(PANELS) * (h + 36)), "#101e2a")
    d = ImageDraw.Draw(img)
    font_path = "C:/Windows/Fonts/msyh.ttc"
    title_f = ImageFont.truetype(font_path, 22)
    fnt = ImageFont.truetype(font_path, 16)
    d.text((14, 8), "施里芬 V26 返工终版 vs V25 vs 15倍 OBJ 对照验收", fill="white", font=title_f)
    for k, nm in enumerate(("15倍 OBJ", "旧版 V25", "返工终版 V26")):
        d.text((14 + k * (w + 14), 40), nm, fill="#bde0df", font=fnt)

    for j, (name, center, view, scale, clip) in enumerate(PANELS):
        y = 74 + j * (h + 36)
        d.text((14, y), name, fill="white", font=fnt)
        zmin, zmax, ymin, ymax = clip
        for k, (tris, cols) in enumerate(scenes):
            keep = (tris[:, :, 2].max(1) >= zmin) & (tris[:, :, 2].min(1) <= zmax)
            keep &= (tris[:, :, 1].max(1) >= ymin) & (tris[:, :, 1].min(1) <= ymax)
            tile = raster(tris[keep], cols[keep], np.array(center), view, [0, 0, -1], (w, h), scale)
            img.paste(tile, (14 + k * (w + 14), y + 24))

    out_png = HERE / "comparison_v26.png"
    img.save(out_png)
    print("Saved comparison:", out_png)
    return out_png


def install_and_package(v26_path, comp_png):
    app = Path.home() / "AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves"
    dest = app / "Schlieffen_V26.na"
    v26_hash = digest(v26_path)

    with tempfile.NamedTemporaryFile(dir=app, prefix="Schlieffen_V26_", suffix=".tmp", delete=False) as tmp:
        scratch = Path(tmp.name)
    try:
        shutil.copyfile(v26_path, scratch)
        assert digest(scratch) == v26_hash
        os.replace(scratch, dest)
    finally:
        scratch.unlink(missing_ok=True)
    assert digest(dest) == v26_hash

    inst = {
        "installed": str(dest),
        "sha256": v26_hash,
        "previous_v25": str(app / "Schlieffen_V25.na"),
        "previous_v25_sha256": digest(app / "Schlieffen_V25.na"),
        "previous_v24": str(app / "Schlieffen_V24.na"),
        "previous_v24_sha256": digest(app / "Schlieffen_V24.na"),
        "game_test": False,
    }
    inst_path = HERE / "installation.json"
    inst_path.write_text(json.dumps(inst, ensure_ascii=False, indent=2), encoding="utf-8")

    archive = HERE / "Schlieffen_V26_Recovery.zip"
    entries = [
        v26_path, HERE / "Schlieffen_V25.na", HERE / "input.na",
        HERE / "Schlieffen_V26.verification.json", inst_path, comp_png,
        HERE / "assemble_and_deliver.py",
    ]
    for name in BRANCHES:
        b = HERE / name
        entries.extend(p for p in sorted(b.iterdir()) if p.is_file() and p.suffix.lower() in {".py", ".json"})
    names = {p.relative_to(HERE).as_posix(): p for p in entries if p.exists()}
    manifest = {n: digest(p) for n, p in names.items()}
    with ZipFile(archive, "w", ZIP_DEFLATED, compresslevel=6) as z:
        for n, p in names.items():
            z.write(p, n)
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    with ZipFile(archive) as z:
        assert z.testzip() is None
    print("Installed:", dest, "sha256:", v26_hash[:16])
    print("Recovery ZIP:", archive, "size:", archive.stat().st_size)


if __name__ == "__main__":
    v26_path, ver = merge_branches()
    comp_png = render_comparison(v26_path)
    install_and_package(v26_path, comp_png)
