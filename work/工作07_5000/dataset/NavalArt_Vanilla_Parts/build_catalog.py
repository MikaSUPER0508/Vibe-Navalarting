# -*- coding: utf-8 -*-
"""
Build a complete, game-independent catalog of NavalArt vanilla parts.

Sources (local install):
  D:\\STEAM\\steamapps\\common\\NavalArt\\NavalArt_Data\\resources.assets
  D:\\STEAM\\steamapps\\common\\NavalArt\\NavalArt_Data\\globalgamemanagers.assets
  D:\\STEAM\\steamapps\\common\\NavalArt\\NavalArt_Data\\Localization\\parts.csv
  D:\\STEAM\\steamapps\\common\\NavalArt\\NavalArt_Data\\Localization\\descriptions.csv

The game serializes parts as GameObjects whose name is the numeric part id and
which carry the PartAttribute MonoBehaviour (MonoScript path id 726).  Part
icons are Texture2D assets whose name is the numeric part id.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import struct
import sys
from collections import Counter, defaultdict

import numpy as np
import UnityPy

GAME_DIR = r"D:\STEAM\steamapps\common\NavalArt"
DATA_DIR = os.path.join(GAME_DIR, "NavalArt_Data")
OUT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_OUT = os.path.join(OUT_DIR, "data")
ICON_OUT = os.path.join(OUT_DIR, "icons")
os.makedirs(DATA_OUT, exist_ok=True)
os.makedirs(ICON_OUT, exist_ok=True)

PART_SCRIPT = 726  # PartAttribute in Assembly-CSharp.dll

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------

def load_csv(path, encoding="utf-8-sig"):
    with open(path, "r", encoding=encoding, newline="") as f:
        return list(csv.reader(f))


def load_dict_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = []
        for r in csv.DictReader(f):
            rows.append({(k or "").replace("\ufeff", "").strip(): v for k, v in r.items()})
        return rows


def to_number(v):
    if v is None:
        return None
    s = str(v).strip().replace(",", "")
    if not s or s in {"?", "-", "N/A", "n/a"}:
        return None
    try:
        f = float(s)
        return int(f) if f.is_integer() else f
    except ValueError:
        return None


def norm_key(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").strip().lower()).strip("_")


def trs_matrix(pos, rot, scale):
    x, y, z, w = rot
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    R = np.array(
        [
            [1 - 2 * (yy + zz), 2 * (xy - wz), 2 * (xz + wy)],
            [2 * (xy + wz), 1 - 2 * (xx + zz), 2 * (yz - wx)],
            [2 * (xz - wy), 2 * (yz + wx), 1 - 2 * (xx + yy)],
        ],
        dtype=np.float64,
    )
    M = np.eye(4)
    M[:3, :3] = R @ np.diag([scale[0], scale[1], scale[2]])
    M[:3, 3] = pos
    return M


def aabb_corners(c, e):
    return np.array(
        [
            [c[0] + sx * e[0], c[1] + sy * e[1], c[2] + sz * e[2]]
            for sx in (-1, 1)
            for sy in (-1, 1)
            for sz in (-1, 1)
        ],
        dtype=np.float64,
    )


# ----------------------------------------------------------------------------
# script names / localization / tables
# ----------------------------------------------------------------------------

def load_script_names():
    env = UnityPy.load(os.path.join(DATA_DIR, "globalgamemanagers.assets"))
    scripts = {}
    for obj in env.objects:
        if obj.type.name == "MonoScript":
            try:
                d = obj.read()
                scripts[obj.path_id] = {
                    "class": d.m_ClassName,
                    "namespace": d.m_Namespace,
                    "assembly": d.m_AssemblyName,
                }
            except Exception:
                pass
    return scripts


def load_localization():
    parts_path = os.path.join(DATA_DIR, "Localization", "parts.csv")
    desc_path = os.path.join(DATA_DIR, "Localization", "descriptions.csv")
    parts = {}
    for r in load_dict_csv(parts_path):
        pid = (r.get("id") or "").strip()
        if pid.startswith("n") and pid[1:].isdigit():
            vals = list(r.values())
            parts[int(pid[1:])] = {
                "id_string": pid,
                "name_zh": r.get("中文名称") or (vals[1] if len(vals) > 1 else ""),
                "name_en": r.get("英文名称") or (vals[2] if len(vals) > 2 else ""),
            }
    desc = {}
    for row in load_csv(desc_path):
        if not row:
            continue
        did = (row[0] or "").strip()
        if did.startswith("d") and did[1:].isdigit():
            desc[int(did[1:])] = {
                "zh": row[1] if len(row) > 1 else "",
                "en": row[2] if len(row) > 2 else "",
            }
    return parts, desc


def load_tables():
    tx = os.path.join(OUT_DIR, "textassets")
    tables = {}
    for fname, key in [
        ("TurretData.txt", "turret"),
        ("AAGunData.txt", "aa_gun"),
        ("AircraftData.txt", "aircraft"),
        ("TorpedoData.txt", "torpedo"),
        ("StaticPartPrice.txt", "price"),
        ("GenericData.txt", "generic"),
    ]:
        rows = load_dict_csv(os.path.join(tx, fname))
        by_id = {}
        for r in rows:
            k = r.get("Id") or r.get("ID") or ""
            if str(k).strip().isdigit():
                by_id.setdefault(int(str(k).strip()), r)
        tables[key] = by_id
    return tables


# ----------------------------------------------------------------------------
# Unity asset extraction
# ----------------------------------------------------------------------------

class Assets:
    def __init__(self):
        self.env = UnityPy.load(os.path.join(DATA_DIR, "resources.assets"))
        self.go = {}
        self.tr = {}
        self.mesh_filter = {}
        self.mesh_renderer = {}
        self.by_go_scripts = defaultdict(list)
        self.mesh_cache = {}
        self.mat_cache = {}

        for obj in self.env.objects:
            t = obj.type.name
            try:
                if t == "GameObject":
                    d = obj.read()
                    self.go[obj.path_id] = (
                        d.m_Name,
                        d.m_Transform.path_id if d.m_Transform else 0,
                        bool(d.m_IsActive),
                    )
                elif t == "Transform":
                    d = obj.read()
                    p, q, s = d.m_LocalPosition, d.m_LocalRotation, d.m_LocalScale
                    self.tr[obj.path_id] = (
                        d.m_Father.path_id if d.m_Father else 0,
                        d.m_GameObject.path_id if d.m_GameObject else 0,
                        [c.path_id for c in d.m_Children] if d.m_Children else [],
                        (p.x, p.y, p.z),
                        (q.x, q.y, q.z, q.w),
                        (s.x, s.y, s.z),
                    )
                elif t == "MeshFilter":
                    d = obj.read()
                    self.mesh_filter[obj.path_id] = (
                        d.m_GameObject.path_id if d.m_GameObject else 0,
                        d.m_Mesh.path_id if d.m_Mesh else 0,
                    )
                elif t == "MeshRenderer":
                    d = obj.read()
                    self.mesh_renderer[obj.path_id] = (
                        d.m_GameObject.path_id if d.m_GameObject else 0,
                        [m.path_id for m in d.m_Materials] if d.m_Materials else [],
                        bool(d.m_Enabled),
                    )
                elif t == "MonoBehaviour":
                    raw = obj.get_raw_data()
                    if len(raw) >= 28:
                        gid = struct.unpack_from("<q", raw, 4)[0]
                        sid = struct.unpack_from("<q", raw, 20)[0]
                        self.by_go_scripts[gid].append(sid)
            except Exception:
                pass

        self.g2mf = defaultdict(list)
        for k, (g, m) in self.mesh_filter.items():
            if g:
                self.g2mf[g].append((k, m))
        self.g2mr = defaultdict(list)
        for k, (g, ms, en) in self.mesh_renderer.items():
            if g:
                self.g2mr[g].append((k, ms, en))

        self.name_to_ids = defaultdict(list)
        for gid, (nm, _, _a) in self.go.items():
            self.name_to_ids[nm].append(gid)

    def mesh_info(self, mid):
        if mid in self.mesh_cache:
            return self.mesh_cache[mid]
        info = None
        try:
            d = self.env.objects[mid].read()
            subs = d.m_SubMeshes or []
            bb = d.m_LocalAABB
            info = {
                "path_id": mid,
                "name": d.m_Name,
                "submeshes": len(subs),
                "vertices": sum(int(s.vertexCount or 0) for s in subs),
                "triangles": sum(int(s.indexCount or 0) // 3 for s in subs),
                "aabb_center": [round(float(bb.m_Center.x), 5), round(float(bb.m_Center.y), 5), round(float(bb.m_Center.z), 5)],
                "aabb_extent": [round(float(bb.m_Extent.x), 5), round(float(bb.m_Extent.y), 5), round(float(bb.m_Extent.z), 5)],
            }
        except Exception:
            info = None
        self.mesh_cache[mid] = info
        return info

    def material_name(self, pid):
        if pid in self.mat_cache:
            return self.mat_cache[pid]
        try:
            n = self.env.objects[pid].read().m_Name
        except Exception:
            n = None
        self.mat_cache[pid] = n
        return n

    def find_part_roots(self):
        pat = re.compile(r"^\d{1,5}$")
        candidates = defaultdict(list)
        for gid, (nm, tid, _a) in self.go.items():
            if pat.match(nm) and self.tr.get(tid, (0, 0, [], None, None, None))[0] == 0:
                candidates[int(nm)].append(gid)
        selected = {}
        for i, gs in candidates.items():
            with_part = [g for g in gs if PART_SCRIPT in self.by_go_scripts.get(g, [])]
            if len(with_part) == 1:
                selected[i] = with_part[0]
            elif len(with_part) > 1:
                # extremely unlikely; keep the one with the most geometry
                selected[i] = max(with_part, key=lambda g: len(self.g2mf.get(g, [])))
        return selected, candidates

    def extract_model(self, gid):
        root_name = self.go[gid][0]
        meshes = {}
        mats = []
        mn = np.array([1e30] * 3, dtype=np.float64)
        mx = np.array([-1e30] * 3, dtype=np.float64)
        nodes = 0
        truncated = False

        def walk(g, M, depth, parent_children):
            nonlocal nodes, truncated, mn, mx
            nodes += 1
            if nodes > 1000:
                truncated = True
                return None
            nm, tid, active_self = self.go.get(g, ("?", 0, False))
            if not active_self:
                return None
            t = self.tr.get(tid)
            if t:
                local = trs_matrix(t[3], t[4], t[5])
                M2 = M @ local
                children = t[2]
            else:
                M2 = M
                children = []

            node = {"name": nm, "path_id": g, "children": []}
            if depth < 6:
                parent_children.append(node)

            for mfid, mid in self.g2mf.get(g, []):
                mi = self.mesh_info(mid)
                if not mi:
                    continue
                meshes.setdefault(mid, mi)
                c = np.array(mi["aabb_center"])
                e = np.array(mi["aabb_extent"])
                pts = (M2[:3, :3] @ aabb_corners(c, e).T).T + M2[:3, 3]
                mn = np.minimum(mn, pts.min(axis=0))
                mx = np.maximum(mx, pts.max(axis=0))

            for mrid, mps, enabled in self.g2mr.get(g, []):
                if not enabled:
                    continue
                for pid in mps:
                    n = self.material_name(pid)
                    if n and n not in mats:
                        mats.append(n)

            kids = node["children"]
            for ch_t in children:
                ch_g = self.tr.get(ch_t, (0, 0, [], None, None, None))[1]
                if not ch_g:
                    continue
                walk(ch_g, M2, depth + 1, kids)

        tree = []
        # Root transform is deliberately not applied: it is the scene pivot and
        # usually includes a large offset (e.g. part 59 is at y = -203).
        walk(gid, np.eye(4), 0, tree)

        mesh_list = list(meshes.values())
        bounds = None
        if mn[0] < 1e29:
            bounds = {
                "min": [round(float(v), 4) for v in mn],
                "max": [round(float(v), 4) for v in mx],
                "center": [round(float((mn[i] + mx[i]) / 2), 4) for i in range(3)],
                "size": [round(float(mx[i] - mn[i]), 4) for i in range(3)],
            }
        return {
            "root_name": root_name,
            "root_path_id": gid,
            "asset_file": "NavalArt_Data/resources.assets",
            "asset_ref": f"resources.assets::GameObject[path_id={gid}]",
            "mesh_count": len(mesh_list),
            "vertices": sum(m["vertices"] for m in mesh_list),
            "triangles": sum(m["triangles"] for m in mesh_list),
            "materials": mats,
            "bounds": bounds,
            "meshes": mesh_list,
            "hierarchy": tree,
            "truncated": truncated,
        }


# ----------------------------------------------------------------------------
# classification / nation
# ----------------------------------------------------------------------------

NATION_RULES = [
    ("Japan", ["japanese", "ijn", "日本"]),
    ("Germany", ["german", "kms", "德国", "德系"]),
    ("USA", ["american", "usn", "usa", "美国", "美系"]),
    ("UK", ["british", "royal navy", "hms", "英国", "英系"]),
    ("France", ["french", "mn ", "法国", "法系"]),
    ("Italy", ["italian", "rm ", "意大利", "意系"]),
    ("USSR", ["soviet", "russian", "ussr", "苏联", "俄罗斯"]),
    ("Sweden", ["swedish", "瑞典"]),
    ("China", ["chinese", "plan", "中国", "中系"]),
    ("Netherlands", ["dutch", "荷兰"]),
    ("Spain", ["spanish", "西班牙"]),
    ("Turkey", ["turkish", "土耳其"]),
    ("Poland", ["polish", "波兰"]),
    ("Finland", ["finnish", "芬兰"]),
    ("Austria-Hungary", ["austro-hungarian", "奥匈"]),
    ("Argentina", ["argentine", "阿根廷"]),
    ("Brazil", ["brazilian", "巴西"]),
    ("Greece", ["greek", "希腊"]),
    ("Ottoman Empire", ["ottoman", "奥斯曼"]),
    ("Portugal", ["portuguese", "葡萄牙"]),
    ("Romania", ["romanian", "罗马尼亚"]),
    ("Thailand", ["thai", "泰国"]),
    ("Yugoslavia", ["yugoslav", "南斯拉夫"]),
    ("India", ["indian", "印度"]),
    ("Australia", ["australian", "澳大利亚"]),
    ("Canada", ["canadian", "加拿大"]),
    ("Norway", ["norwegian", "挪威"]),
    ("Denmark", ["danish", "丹麦"]),
    ("Egypt", ["egyptian", "埃及"]),
    ("Korea", ["korean", "韩国", "朝鲜"]),
]


def infer_nation(en, zh):
    low = (en or "").lower()
    for nation, keys in NATION_RULES:
        for k in keys:
            if k in low or (zh and k in zh):
                return nation
    return None


HULL_WORDS = [
    "hull", "deck", "bulkhead", "armor", "armour", "bridge", " stair", "ladder",
    "door", "window", "floor", "wall", "platform", "block", "hull block",
    "船体", "甲板", "舱壁", "装甲", "舰桥", "楼梯", "梯", "门", "窗", "平台",
]
WEAPON_WORDS = [
    "gun", "turret", "launcher", "missile", "torpedo", "depth charge", "rocket",
    "mortar", "hedgehog", "squid", "limbo", "vls", "ciws", "cannon", "howitzer",
    "炮", "导弹", "鱼雷", "深弹", "火箭", "发射",
]
MODULE_WORDS = [
    "radar", "rangefinder", "range finder", "director", "searchlight", "engine",
    "boiler", "turbine", "propeller", "rudder", "shaft", "funnel", "catapult",
    "thruster", "ballast", "pump", "generator", "motor", "雷达", "测距", "火控",
    "探照灯", "引擎", "锅炉", "螺旋桨", "舵", "烟囱", "弹射", "推进",
]
DECO_WORDS = [
    "anchor", "mast", "railing", "rail", "flag", "life ring", "statue", "emblem",
    "letter", "text", "telescope", "bollard", "crane", "vent", "pipe", "hatch",
    "rope", "fence", "net", "boat", "dinghy", "chain", "锚", "桅杆", "栏杆",
    "旗", "救生", "雕像", "徽", "字母", "文字", "望远镜", "系缆", "吊车",
    "通风", "管", "舱口", "缆", "网", "艇",
]


def classify(i, en, zh, comps):
    cset = set(comps)
    if "Aircraft_Rts" in cset:
        return "aircraft", "aircraft"
    if "Weapon_Turrent" in cset:
        return "weapon", "naval_gun"
    if "Weapon_AntiAirGun" in cset:
        return "weapon", "aa_gun"
    if "Weapon_Torpedo" in cset:
        return "weapon", "torpedo_launcher"
    if "Weapon_ASMLauncher" in cset:
        return "weapon", "missile_launcher"
    if "DepthChargeLauncher" in cset:
        return "weapon", "depth_charge"
    if "Part_Engine" in cset or "Part_EngineEntity" in cset:
        return "engine", "engine"
    if "Part_RangeFinder" in cset:
        return "module", "rangefinder"
    if "Part_Rotate" in cset:
        return "module", "radar"
    if "Part_Rudder" in cset:
        return "module", "rudder"
    if "Part_Propeller" in cset:
        return "module", "propeller"
    if "Part_SubTank" in cset:
        return "module", "ballast_tank"
    if "Part_Catapult" in cset:
        return "module", "catapult"
    if "Part_Hangar" in cset:
        return "base", "hangar"
    if "Part_TakeOffPath" in cset:
        return "decoration", "deck_marking"
    if "Part_MeshReplacer" in cset or "AdjustableHull" in cset or "AdvancedAdjustableHull" in cset or "VertexEditHull" in cset:
        return "base", "hull"
    if "Part_MultiColorDeco" in cset or "Part_Flag" in cset or "Part_Rope" in cset:
        return "decoration", "decoration"
    if "Part_ReferenceImage" in cset:
        return "decoration", "reference"
    if "CustomPart" in cset:
        return "base", "custom_part"
    if "Part_Counterweight" in cset:
        return "module", "counterweight"
    if "Part_Fin" in cset:
        return "module", "fin"
    if "PartColorMask" in cset:
        return "decoration", "shell_model"

    text = ((en or "") + " " + (zh or "")).lower()
    if any(w in text for w in WEAPON_WORDS):
        return "weapon", "weapon_other"
    if any(w in text for w in MODULE_WORDS):
        return "module", "module_other"
    if any(w in text for w in HULL_WORDS):
        return "base", "structure"
    if any(w in text for w in DECO_WORDS):
        return "decoration", "decoration"
    return "base" if i <= 10 else "decoration", "unknown"


# ----------------------------------------------------------------------------
# main build
# ----------------------------------------------------------------------------

def main():
    print("loading scripts / localization / tables...", flush=True)
    scripts = load_script_names()
    parts, desc = load_localization()
    tables = load_tables()

    print("loading resources.assets (this can take a while)...", flush=True)
    assets = Assets()
    selected, candidates = assets.find_part_roots()
    print(f"part roots: {len(selected)} / candidates {len(candidates)}", flush=True)

    # icons
    print("exporting icons...", flush=True)
    icons = {}
    tex_by_id = defaultdict(list)
    for obj in assets.env.objects:
        if obj.type.name != "Texture2D":
            continue
        try:
            d = obj.read()
            nm = d.m_Name or ""
            if nm.isdigit():
                tex_by_id[int(nm)].append((d.m_Width * d.m_Height, obj.path_id, d))
        except Exception:
            pass
    for i, lst in tex_by_id.items():
        lst.sort(key=lambda x: x[0], reverse=True)
        _, pid, d = lst[0]
        try:
            img = d.image
            rel = f"icons/{i:04d}.png"
            img.save(os.path.join(OUT_DIR, rel))
            icons[i] = {"file": rel, "width": img.width, "height": img.height, "texture_path_id": pid}
        except Exception as e:
            print("icon error", i, repr(e), flush=True)
    print(f"icons exported: {len(icons)}", flush=True)

    records = []
    for i in range(1670):
        p = parts.get(i, {})
        d = desc.get(i, {})
        en = (p.get("name_en") or "").strip()
        zh = (p.get("name_zh") or "").strip()
        desc_en = (d.get("en") or "").strip()
        desc_zh = (d.get("zh") or "").strip()

        model = None
        comp_classes = []
        comp_scripts = []
        if i in selected:
            gid = selected[i]
            try:
                model = assets.extract_model(gid)
            except Exception as e:
                print("model error", i, repr(e), flush=True)
                model = None
            sids = sorted(set(assets.by_go_scripts.get(gid, [])))
            comp_scripts = sids
            comp_classes = [scripts.get(s, {}).get("class") or f"script_{s}" for s in sids]
            if model:
                model["component_classes"] = comp_classes
                model["component_scripts"] = sids

        category, subcategory = classify(i, en, zh, comp_classes)

        tags = []
        for c in comp_classes:
            if c == "PartAttribute":
                continue
            t = c.replace("Weapon_", "").replace("Part_", "")
            t = re.sub(r"(?<!^)(?=[A-Z])", "_", t).lower()
            if t not in tags:
                tags.append(t)
        if subcategory not in tags:
            tags.append(subcategory)

        price = tables["price"].get(i, {})
        generic = tables["generic"].get(i, {})
        stats = {
            "price": to_number(price.get("Price")),
            "year": to_number(generic.get("Year")),
            "weight_t": to_number(generic.get("Weight")),
            "hp_override": to_number(generic.get("OverrideHP")),
        }
        for key in ("turret", "aa_gun", "aircraft", "torpedo"):
            row = tables[key].get(i)
            if row:
                clean = {}
                for k, v in row.items():
                    if not k or k in ("Id", "ID"):
                        continue
                    clean[norm_key(k)] = v
                stats[key] = clean
        stats = {k: v for k, v in stats.items() if v not in (None, {}, "")}

        rec = {
            "id": i,
            "id_string": f"n{i}",
            "save_id": i,
            "name_zh": zh,
            "name_en": en,
            "description_zh": desc_zh,
            "description_en": desc_en,
            "category": category,
            "subcategory": subcategory,
            "tags": tags,
            "nation": infer_nation(en, zh),
            "components": comp_classes,
            "stats": stats,
            "model": model,
            "icon": icons.get(i),
            "flags": {
                "has_localization": bool(p),
                "has_description": bool(d),
                "has_model": model is not None,
                "has_geometry": bool(model and model["mesh_count"]),
                "has_icon": i in icons,
            },
        }
        records.append(rec)
        if i % 250 == 0:
            print(f"  {i}/1670", flush=True)

    meta = {
        "game": "NavalArt",
        "steam_appid": 842780,
        "steam_buildid": "26890371",
        "install_dir": GAME_DIR,
        "unity_version": "2021.3.34f1",
        "part_count": len(records),
        "id_range": [0, 1669],
        "generated_by": "build_catalog.py",
        "sources": [
            "NavalArt_Data/resources.assets",
            "NavalArt_Data/globalgamemanagers.assets",
            "NavalArt_Data/Localization/parts.csv",
            "NavalArt_Data/Localization/descriptions.csv",
            "NavalArt_Data/TextAssets (TurretData, AAGunData, AircraftData, TorpedoData, StaticPartPrice, GenericData)",
        ],
        "notes": [
            "Part id in save files and prefabs is the integer id; localization keys use n<id> and d<id>.",
            "Model root is the GameObject named <id> carrying the PartAttribute script (MonoScript path id 726).",
            "Some hull parts have no serialized mesh because geometry is generated at runtime; see flags.has_geometry.",
            "Icon is the game's own 256x256 part preview texture named <id>.",
            "category/subcategory are inferred from the component classes and part name; components are authoritative.",
        ],
    }

    payload = {"meta": meta, "parts": records}
    print("writing JSON...", flush=True)
    with open(os.path.join(DATA_OUT, "navalart_parts.json"), "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    with open(os.path.join(DATA_OUT, "navalart_parts.jsonl"), "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("writing CSV...", flush=True)
    fields = [
        "id", "id_string", "name_en", "name_zh", "category", "subcategory", "nation",
        "price", "year", "weight_t", "hp_override",
        "has_model", "has_geometry", "mesh_count", "vertices", "triangles",
        "materials", "top_meshes", "bounds_size", "components", "tags",
        "icon", "description_en", "description_zh",
    ]
    with open(os.path.join(DATA_OUT, "navalart_parts.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in records:
            m = r.get("model") or {}
            b = (m.get("bounds") or {}).get("size")
            w.writerow({
                "id": r["id"],
                "id_string": r["id_string"],
                "name_en": r["name_en"],
                "name_zh": r["name_zh"],
                "category": r["category"],
                "subcategory": r["subcategory"],
                "nation": r["nation"] or "",
                "price": (r["stats"].get("price") if r["stats"] else "") or "",
                "year": (r["stats"].get("year") if r["stats"] else "") or "",
                "weight_t": (r["stats"].get("weight_t") if r["stats"] else "") or "",
                "hp_override": (r["stats"].get("hp_override") if r["stats"] else "") or "",
                "has_model": r["flags"]["has_model"],
                "has_geometry": r["flags"]["has_geometry"],
                "mesh_count": m.get("mesh_count", ""),
                "vertices": m.get("vertices", ""),
                "triangles": m.get("triangles", ""),
                "materials": "|".join(m.get("materials", [])),
                "top_meshes": "|".join(x["name"] for x in (m.get("meshes") or [])[:12]),
                "bounds_size": "x".join(str(x) for x in b) if b else "",
                "components": "|".join(r["components"]),
                "tags": "|".join(r["tags"]),
                "icon": (r.get("icon") or {}).get("file", ""),
                "description_en": r["description_en"],
                "description_zh": r["description_zh"],
            })

    # components summary
    summary = Counter()
    for r in records:
        summary[(r["category"], r["subcategory"])] += 1
    with open(os.path.join(DATA_OUT, "summary.json"), "w", encoding="utf-8") as f:
        json.dump({
            "total": len(records),
            "by_category": dict(Counter(r["category"] for r in records)),
            "by_subcategory": {f"{k[0]}/{k[1]}": v for k, v in summary.most_common()},
            "with_model": sum(1 for r in records if r["flags"]["has_model"]),
            "with_geometry": sum(1 for r in records if r["flags"]["has_geometry"]),
            "with_icon": sum(1 for r in records if r["flags"]["has_icon"]),
            "missing_model_ids": [r["id"] for r in records if not r["flags"]["has_model"]],
            "missing_geometry_ids": [r["id"] for r in records if r["flags"]["has_model"] and not r["flags"]["has_geometry"]],
            "missing_icon_ids": [r["id"] for r in records if not r["flags"]["has_icon"]],
            "missing_localization_ids": [r["id"] for r in records if not r["flags"]["has_localization"]],
        }, f, ensure_ascii=False, indent=1)

    print("done:", len(records), "parts", flush=True)


if __name__ == "__main__":
    main()
