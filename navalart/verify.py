"""离线验收闸门：结构审计 + 701 朝向/体积/上下顺序 + 世界坐标倒置 + 可选的接缝/涂装物理/缆线检查。

面向 Agent 造船的「一锤定音」检查：`audit_na` 只管结构，701 的朝向、体积与
上下顺序必须用世界网格回读才能判定。本模块把这些合进一个 JSON 报告，`passed`
是唯一判据。

检查分组：
* 始终启用：结构审计、701 ABCD 朝向、签名体积、本地 AB/CD 与 I–IV 上下顺序、
  件数上限、**世界坐标倒置**（旋转/负缩放导致 AB 实际在 CD 之下）。
* 可选（显式开启才计入 `passed`，阈值可调）：
  - ``check_seams``：701 跨件顶点的空间近邻校验（容差默认 0.001 m），
    处于 ``(容差, 近邻带宽]`` 的顶点对视为「疑似未吸附的接缝」。
  - ``check_livery``：薄片状 0/701 件（最小尺寸 ≤ 阈值）必须 ``ignorePhysics="true"``。
  - ``check_cables``：细长 0/701 件（直径小、长度大）疑似缆线，应改用原版 251 号件。

边界：不校验游戏内加载、碰撞、浮力、材质。
"""
from __future__ import annotations

from pathlib import Path

from . import _kit

DEFAULT_FORWARD = (0.0, 0.0, 1.0)
DEFAULT_SEAM_TOLERANCE = 0.001
DEFAULT_SEAM_BAND = 0.005
DEFAULT_LIVERY_MAX_THICKNESS = 0.02
DEFAULT_LIVERY_MAX_SIZE = 3.5
DEFAULT_LIVERY_MIN_Y = 0.0
DEFAULT_LIVERY_MAX_ARMOR = {0: 5.0, 701: 32.0}
DEFAULT_LIVERY_MAX_VOLUME = {0: 0.125, 701: 1.5}
DEFAULT_CABLE_MAX_DIAMETER = 0.05
DEFAULT_CABLE_MIN_LENGTH = 1.0
#: 原版链节件（来自构件目录：163/191/228/1114–1121）
STOCK_CHAIN_IDS = frozenset({163, 191, 228, 1114, 1115, 1116, 1117, 1118, 1119, 1120, 1121})
DEFAULT_ANCHOR_CHAIN_MIN_GROUP = 6
DEFAULT_ANCHOR_CHAIN_MAX_SIZE = 0.5
#: 世界坐标上下判定时，本地上下轴与竖直方向夹角的余弦阈值（低于则跳过）
DEFAULT_WORLD_UP_MIN_COS = 0.25


def _check_701(part, geometry, forward, tolerance=1e-9, world_up_min_cos=DEFAULT_WORLD_UP_MIN_COS,
               mesh_cache=None) -> dict:
    """回读一个 701 件：ABCD 朝向、体积、本地上下顺序、世界坐标倒置。"""
    import numpy as np

    instance_id = int(part.get("instanceId"))
    try:
        if mesh_cache is not None and instance_id in mesh_cache:
            vertices, faces = mesh_cache[instance_id]
        else:
            vertices, faces = geometry.mesh(part)
            if mesh_cache is not None:
                mesh_cache[instance_id] = (vertices, faces)
    except ValueError as exc:
        return {"instanceId": instance_id, "ok": False, "errors": [str(exc)]}

    forward_vector = np.asarray(forward, dtype=float)
    front = vertices[faces[:2]]
    front_normal = np.cross(
        front[:, 1] - front[:, 0], front[:, 2] - front[:, 0]
    ).sum(axis=0)
    forward_delta = float((vertices[:4].mean(axis=0) - vertices[4:].mean(axis=0)) @ forward_vector)
    signed_volume = float(geometry.volume(vertices, faces))

    errors = []
    if forward_delta <= 0:
        errors.append(f"ABCD 平均前向坐标不大于对侧（forward_delta={forward_delta:.6f}）")
    if float(front_normal @ forward_vector) <= 0:
        errors.append("ABCD 面法线不朝前")
    if signed_volume <= tolerance:
        errors.append(f"签名体积非正（{signed_volume:.6g} m³）")

    ordering = _local_ordering(part)
    if ordering is not None and not ordering["ok"]:
        errors.append("AB 不在 CD 之上，或 I/II 不在 III/IV 之上（本地坐标，违反放置约定）")

    inversion = _world_ordering(vertices, world_up_min_cos)
    if inversion["violated"]:
        errors.append(inversion["reason"])

    return {
        "instanceId": instance_id,
        "ok": not errors,
        "forward_delta": forward_delta,
        "front_normal_forward": float(front_normal @ forward_vector),
        "signed_volume": signed_volume,
        "ordering": ordering,
        "inversion": inversion,
        "errors": errors,
    }


def _local_ordering(part, tolerance=1e-9) -> dict | None:
    """检查本地坐标下 701 顶点的上下约定：A/B、I/II 在上，C/D、III/IV 在下。"""
    vd = part.find("vertexData")
    if vd is None:
        return None
    try:
        def mean_y(keys):
            return sum(float(vd.get(key + "y")) for key in keys) / len(keys)

        ab = mean_y(("a", "b"))
        cd = mean_y(("c", "d"))
        i_ii = mean_y(("i", "ii"))
        iii_iv = mean_y(("iii", "iv"))
        ys = {key: float(vd.get(key + "y")) for key in ("a", "b", "c", "d", "i", "ii", "iii", "iv")}
    except (TypeError, ValueError):
        return {"ok": False, "error": "vertexData 缺少可解析的 y 坐标"}
    means_ok = ab >= cd - tolerance and i_ii >= iii_iv - tolerance
    # 均值可能掩盖单侧倒置（极端斜切件）：再逐对比较 A↔C、B↔D、I↔III、II↔IV
    pairwise_ok = all(
        ys[top] >= ys[bottom] - tolerance
        for top, bottom in (("a", "c"), ("b", "d"), ("i", "iii"), ("ii", "iv"))
    )
    return {"ok": means_ok and pairwise_ok, "ab_mean_y": ab, "cd_mean_y": cd,
            "i_ii_mean_y": i_ii, "iii_iv_mean_y": iii_iv,
            "means_ok": means_ok, "pairwise_ok": pairwise_ok}


def _world_ordering(vertices, min_cos=DEFAULT_WORLD_UP_MIN_COS) -> dict:
    """检查世界坐标下 701 是否被旋转/负缩放上下倒置。

    分别用前端（A/B 均值减 C/D 均值）与后端（I/II 均值减 III/IV 均值）经变换后的
    世界方向判断：若它几乎水平（例如立墙），上下无意义则跳过；若明显朝下则判定倒置。
    """
    import numpy as np

    checked = False
    cosines = []
    for label, top, bottom in (
        ("AB 在 CD", vertices[:2], vertices[2:4]),
        ("I/II 在 III/IV", vertices[4:6], vertices[6:8]),
    ):
        world_up = top.mean(axis=0) - bottom.mean(axis=0)
        length = float(np.linalg.norm(world_up))
        if length < 1e-9:
            continue
        cos_up = float(world_up[1] / length)
        if abs(cos_up) < min_cos:
            continue
        checked = True
        cosines.append(cos_up)
        if cos_up < 0:
            return {"checked": True, "skipped": False, "violated": True, "cos_up": cos_up,
                    "reason": f"世界坐标下 {label} 之下（旋转/负缩放导致上下倒置）"}
    if not checked:
        return {"checked": False, "skipped": True, "violated": False, "reason": None}
    return {"checked": True, "skipped": False, "violated": False,
            "cos_up": min(cosines), "reason": None}


def _seam_report(parts_701, geometry, tolerance, band, allow_gap=0.0, mesh_cache=None) -> dict:
    """跨件接缝检查：顶点-顶点 + 顶点-三角面（覆盖 T 型接缝）。

    支持 0 / 701（1669 无法用 native_geometry 取网格，会记入 unsupported）。
    距离分类：≤ tolerance 算重合；≤ allow_gap 算刻意预留缝隙；
    其余 ≤ band 算疑似未吸附接缝（判失败）。
    """
    import numpy as np

    search_band = max(float(band), float(allow_gap))
    parts = [part for part in parts_701 if part.get("id") in ("0", "701")]
    unsupported = sorted({part.get("id") for part in parts_701 if part.get("id") not in ("0", "701")})
    meshes = []
    for index, part in enumerate(parts):
        instance_id = int(part.get("instanceId"))
        try:
            if mesh_cache is not None and instance_id in mesh_cache:
                vertices, faces = mesh_cache[instance_id]
            else:
                vertices, faces = geometry.mesh(part)
                if mesh_cache is not None:
                    mesh_cache[instance_id] = (vertices, faces)
        except ValueError:
            continue
        meshes.append((index, instance_id, np.asarray(vertices, dtype=float),
                       np.asarray(faces, dtype=int)))

    # ---------- 顶点-顶点 ----------
    cells: dict[tuple, list] = {}
    for index, _, vertices, _ in meshes:
        for vertex_index, point in enumerate(vertices):
            key = tuple(np.floor(point / search_band).astype(int))
            cells.setdefault(key, []).append((index, vertex_index, point))

    offsets = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1)]
    coincident = 0
    intentional = 0
    near_miss = []
    seen = set()
    # 记录已在顶点-顶点阶段判定的 (part_idx, vertex_idx, other_part_idx)，避免顶点-面重复报警
    vv_handled: set[tuple[int, int, int]] = set()
    for key, bucket in cells.items():
        for (pi, vi, pa) in bucket:
            for dx, dy, dz in offsets:
                other = cells.get((key[0] + dx, key[1] + dy, key[2] + dz))
                if not other:
                    continue
                for (pj, vj, pb) in other:
                    if pj == pi:
                        continue
                    pair_key = (pi, vi, pj, vj) if (pi, vi) < (pj, vj) else (pj, vj, pi, vi)
                    if pair_key in seen:
                        continue
                    seen.add(pair_key)
                    distance = float(np.linalg.norm(pa - pb))
                    if distance <= tolerance:
                        coincident += 1
                        vv_handled.add((pi, vi, pj))
                        vv_handled.add((pj, vj, pi))
                    elif distance <= allow_gap:
                        intentional += 1
                        vv_handled.add((pi, vi, pj))
                        vv_handled.add((pj, vj, pi))
                    elif distance <= band:
                        vv_handled.add((pi, vi, pj))
                        vv_handled.add((pj, vj, pi))
                        near_miss.append({
                            "kind": "vertex-vertex",
                            "part_a": int(parts[pi].get("instanceId")),
                            "vertex_a": vi,
                            "part_b": int(parts[pj].get("instanceId")),
                            "vertex_b": vj,
                            "distance_m": round(distance, 6),
                        })

    # ---------- 顶点-三角面（T 型接缝） ----------
    # 网格尺寸必须按模型尺度自适应：用带宽容差当格子会在 3 米零件上产生百万级格子
    all_points = np.vstack([vertices for _, _, vertices, _ in meshes]) if meshes else None
    if all_points is not None and len(all_points):
        extent = float((all_points.max(axis=0) - all_points.min(axis=0)).max())
    else:
        extent = 1.0
    grid = max(search_band, extent / 64.0, 0.1)
    triangle_cells: dict[tuple, list] = {}
    tri_chunks = []
    owner_chunks = []
    base = 0
    for index, _, vertices, faces in meshes:
        world_tris = vertices[faces]  # (n, 3, 3)
        if not len(world_tris):
            continue
        tri_chunks.append(world_tris)
        owner_chunks.append(np.full(len(world_tris), index, dtype=int))
        lows = np.floor((world_tris.min(axis=1) - search_band) / grid).astype(int)
        highs = np.floor((world_tris.max(axis=1) + search_band) / grid).astype(int)
        for offset in range(len(world_tris)):
            lo, hi = lows[offset], highs[offset]
            tid = base + offset
            for ix in range(int(lo[0]), int(hi[0]) + 1):
                for iy in range(int(lo[1]), int(hi[1]) + 1):
                    for iz in range(int(lo[2]), int(hi[2]) + 1):
                        triangle_cells.setdefault((ix, iy, iz), []).append(tid)
        base += len(world_tris)

    tri_array = np.concatenate(tri_chunks, axis=0) if tri_chunks else np.empty((0, 3, 3), dtype=float)
    tri_owners = np.concatenate(owner_chunks, axis=0) if owner_chunks else np.empty((0,), dtype=int)

    surface_coincident = 0
    for index, instance_id, vertices, _ in meshes:
        for vertex_index, point in enumerate(vertices):
            key = tuple(np.floor(point / grid).astype(int))
            candidate_ids = triangle_cells.get(key)
            if not candidate_ids:
                continue
            cand_arr = np.asarray(candidate_ids, dtype=int)
            owners = tri_owners[cand_arr]
            mask = owners != index
            if not mask.any():
                continue
            cand_arr = cand_arr[mask]
            owners = owners[mask]
            # 排除已在顶点-顶点阶段处理过的同一目标件，防止重复计数/误报
            keep = np.array(
                [(index, vertex_index, int(owner)) not in vv_handled for owner in owners],
                dtype=bool,
            )
            if not keep.any():
                continue
            cand_arr = cand_arr[keep]
            owners = owners[keep]
            distances = _point_triangle_distances(point, tri_array[cand_arr])
            min_idx = int(np.argmin(distances))
            distance = float(distances[min_idx])
            if distance <= tolerance:
                surface_coincident += 1
            elif distance <= allow_gap:
                intentional += 1
            elif distance <= band:
                near_miss.append({
                    "kind": "vertex-surface",
                    "part_a": instance_id,
                    "vertex_a": vertex_index,
                    "part_b": int(parts[int(owners[min_idx])].get("instanceId")),
                    "distance_m": round(distance, 6),
                })
    return {
        "enabled": True,
        "tolerance_m": tolerance,
        "band_m": band,
        "allow_gap_m": allow_gap,
        "search_band_m": search_band,
        "coincident_pairs": coincident,
        "surface_coincident_pairs": surface_coincident,
        "intentional_gap_pairs": intentional,
        "near_miss_pairs": len(near_miss),
        "samples": near_miss[:20],
        "checked_parts": len(meshes),
        "unsupported_types": unsupported,
    }


def _segment_distances(point, starts, ends):
    import numpy as np

    direction = ends - starts
    denominator = np.maximum(np.einsum("ij,ij->i", direction, direction), 1e-20)
    t = np.clip(np.einsum("ij,ij->i", point - starts, direction) / denominator, 0.0, 1.0)
    closest = starts + direction * t[:, None]
    return np.linalg.norm(closest - point, axis=1)


def _point_triangle_distances(point, triangles):
    """向量化的点到三角面距离（距离超出三角形时退化为到三条边的最小距离）。"""
    import numpy as np

    a, b, c = triangles[:, 0], triangles[:, 1], triangles[:, 2]
    normal = np.cross(b - a, c - a)
    normal_sq = np.maximum(np.einsum("ij,ij->i", normal, normal), 1e-20)
    w = point - a
    plane_projection = np.einsum("ij,ij->i", w, normal)
    plane_distance = np.abs(plane_projection) / np.sqrt(normal_sq)
    projected = point - normal * (plane_projection / normal_sq)[:, None]

    v0, v1 = b - a, c - a
    v2 = projected - a
    d00 = np.einsum("ij,ij->i", v0, v0)
    d01 = np.einsum("ij,ij->i", v0, v1)
    d11 = np.einsum("ij,ij->i", v1, v1)
    d20 = np.einsum("ij,ij->i", v2, v0)
    d21 = np.einsum("ij,ij->i", v2, v1)
    denominator = d00 * d11 - d01 * d01
    denominator = np.where(np.abs(denominator) < 1e-20, 1e-20, denominator)
    v = (d11 * d20 - d01 * d21) / denominator
    wb = (d00 * d21 - d01 * d20) / denominator
    u = 1.0 - v - wb
    inside = (u >= -1e-9) & (v >= -1e-9) & (wb >= -1e-9)
    edge = np.minimum(
        np.minimum(_segment_distances(point, a, b), _segment_distances(point, b, c)),
        _segment_distances(point, c, a),
    )
    return np.where(inside, plane_distance, edge)


def _geometry_parts(parts, geometry):
    """为每个 0/701 件返回 (part, 本地缩放尺寸) 供尺寸类检查使用。

    去掉旋转后再取包围盒：世界 AABB 会被旋转放大，把薄片误判成厚件。
    """
    import copy
    import numpy as np

    result = []
    for part in parts:
        try:
            local = copy.deepcopy(part)
            rotation = local.find("rotation")
            if rotation is not None:
                for axis in ("x", "y", "z"):
                    rotation.set(axis, "0")
            vertices, _ = geometry.mesh(local)
        except ValueError:
            continue
        dims = np.asarray(vertices).max(axis=0) - np.asarray(vertices).min(axis=0)
        result.append((part, np.sort(dims)))
    return result


def _livery_report(parts, geometry, max_thickness, max_size, min_y=0.0,
                   armor_limits=None, volume_limits=None, geom_parts=None) -> dict:
    """疑似纯涂装薄片：薄、尺寸受限、装甲薄、高于水线、体积不超过上限。

    这些边界来自项目笔记里彼得罗的筛选口径（其他船可按需调整）。
    """
    armor_limits = armor_limits or DEFAULT_LIVERY_MAX_ARMOR
    volume_limits = volume_limits or DEFAULT_LIVERY_MAX_VOLUME
    violations = []
    details = []
    items = geom_parts if geom_parts is not None else _geometry_parts(parts, geometry)
    for part, dims in items:
        part_type = int(part.get("id") or 0)
        armor_element = part.find("armor")
        armor = None
        if armor_element is not None and armor_element.get("value") not in (None, ""):
            try:
                armor = float(armor_element.get("value"))
            except ValueError:
                armor = None
        position = part.find("position")
        y = 0.0
        if position is not None and position.get("y") not in (None, ""):
            try:
                y = float(position.get("y"))
            except ValueError:
                y = 0.0
        volume = float(dims[0] * dims[1] * dims[2])
        candidate = (
            dims[0] <= max_thickness
            and dims[2] <= max_size
            and volume <= volume_limits.get(part_type, volume_limits.get(701, 1.5))
            and y >= min_y
            and (armor is None or armor <= armor_limits.get(part_type, armor_limits.get(701, 32.0)))
        )
        if candidate and part.get("ignorePhysics") != "true":
            instance_id = int(part.get("instanceId"))
            violations.append(instance_id)
            details.append({"instanceId": instance_id, "part_type": part_type,
                            "dims_m": [round(float(v), 6) for v in dims],
                            "armor_mm": armor, "y_m": y, "volume_m3": round(volume, 6)})
    return {"enabled": True, "max_thickness_m": max_thickness, "max_size_m": max_size,
            "min_y_m": min_y, "max_armor_mm": armor_limits, "max_volume_m3": volume_limits,
            "violations": violations, "details": details[:20], "candidates_checked": len(parts)}


def _cable_report(parts, geometry, max_diameter, min_length, geom_parts=None) -> dict:
    candidates = []
    items = geom_parts if geom_parts is not None else _geometry_parts(parts, geometry)
    for part, dims in items:
        if dims[0] <= max_diameter and dims[1] <= max_diameter and dims[2] >= min_length:
            candidates.append(int(part.get("instanceId")))
    return {"enabled": True, "max_diameter_m": max_diameter, "min_length_m": min_length,
            "candidates": candidates}


def _anchor_chain_report(parts, geometry, min_group, max_size, stock_chain_ids, geom_parts=None) -> dict:
    """疑似用 0/701 小件堆砌的锚链：按尺寸聚类，重复数量达到阈值的簇判为候选。

    这是启发式：只统计重复的小尺寸 0/701 件（最大边 ≤ ``max_size``，同尺寸簇
    数量 ≥ ``min_group``）。链节本身用原版 163/191/228/1114–1121 时不报。
    """
    clusters: dict[tuple, list] = {}
    stock_chain = 0
    for part in parts:
        if part.get("id") in {str(i) for i in stock_chain_ids}:
            stock_chain += 1
    items = geom_parts if geom_parts is not None else _geometry_parts(parts, geometry)
    for part, dims in items:
        if dims[2] > max_size:
            continue
        key = tuple(round(float(v), 2) for v in dims)
        clusters.setdefault(key, []).append(int(part.get("instanceId")))
    candidates = [
        {"dims_m": list(key), "count": len(ids), "sample_ids": ids[:5]}
        for key, ids in clusters.items() if len(ids) >= min_group
    ]
    return {"enabled": True, "stock_chain_parts": stock_chain,
            "min_group": min_group, "max_size_m": max_size,
            "candidates": candidates}


def verify_file(path, forward=DEFAULT_FORWARD, max_parts=None, *,
                check_seams=False, seam_tolerance=DEFAULT_SEAM_TOLERANCE,
                seam_band=DEFAULT_SEAM_BAND, seam_allow_gap=0.0,
                check_livery=False, livery_max_thickness=DEFAULT_LIVERY_MAX_THICKNESS,
                livery_max_size=DEFAULT_LIVERY_MAX_SIZE,
                livery_min_y=DEFAULT_LIVERY_MIN_Y,
                livery_max_armor_0=5.0, livery_max_armor_701=32.0,
                livery_max_volume_0=0.125, livery_max_volume_701=1.5,
                check_cables=False, cable_max_diameter=DEFAULT_CABLE_MAX_DIAMETER,
                cable_min_length=DEFAULT_CABLE_MIN_LENGTH,
                check_anchor_chain=False,
                anchor_chain_min_group=DEFAULT_ANCHOR_CHAIN_MIN_GROUP,
                anchor_chain_max_size=DEFAULT_ANCHOR_CHAIN_MAX_SIZE) -> dict:
    """校验单个 `.na`；任何输入都返回 JSON 报告，不抛异常。"""
    audit_na = _kit.module("audit_na")
    geometry = _kit.module("native_geometry")
    label = str(path)
    try:
        model = audit_na.load_model(Path(path))
    except Exception as exc:  # noqa: BLE001 - 验收接口不该让调用方面对异常分支
        return {
            "passed": False,
            "file": label,
            "errors": [f"{type(exc).__name__}: {exc}"],
            "checks": {"audit": False},
            "game_runtime_test": False,
        }

    report = model.report
    errors = list(report.get("errors", []))
    if max_parts is not None and report.get("parts", 0) > max_parts:
        errors.append(f"件数 {report.get('parts')} 超过上限 {max_parts}")

    parts_701 = [part for part in model.parts.values() if part.get("id") == "701"]
    parts_livery = [part for part in model.parts.values() if part.get("id") in ("0", "701")]
    mesh_cache = {}
    checked = [_check_701(part, geometry, forward, mesh_cache=mesh_cache) for part in parts_701]
    violations = [item for item in checked if not item["ok"]]
    ordering_violations = sum(
        1 for item in checked if (item.get("ordering") or {}).get("ok") is False
    )
    inversion_violations = sum(
        1 for item in checked if (item.get("inversion") or {}).get("violated") is True
    )
    for item in violations:
        errors.append(f"701 instanceId={item['instanceId']}: " + "；".join(item["errors"]))

    checks = {
        "audit": report.get("passed", False),
        "max_parts": max_parts is None or report.get("parts", 0) <= max_parts,
        "orientation_701": {"checked": len(checked), "violations": len(violations)},
        "ordering_701": {"checked": len(checked), "violations": ordering_violations},
        "inversion_701": {"checked": len(checked), "violations": inversion_violations},
    }

    if check_seams:
        seams = _seam_report(list(model.parts.values()), geometry, seam_tolerance,
                             seam_band, allow_gap=seam_allow_gap, mesh_cache=mesh_cache)
        checks["seams"] = seams
        if seams["near_miss_pairs"]:
            errors.append(
                f"跨件疑似未吸附接缝 {seams['near_miss_pairs']} 对（容差 {seam_tolerance} m，"
                f"允许缝隙 {seam_allow_gap} m）"
            )

    geom_parts = None
    if check_livery or check_cables or check_anchor_chain:
        geom_parts = _geometry_parts(parts_livery, geometry)

    if check_livery:
        livery = _livery_report(
            parts_livery, geometry, livery_max_thickness, livery_max_size,
            min_y=livery_min_y,
            armor_limits={0: livery_max_armor_0, 701: livery_max_armor_701},
            volume_limits={0: livery_max_volume_0, 701: livery_max_volume_701},
            geom_parts=geom_parts,
        )
        checks["livery_physics"] = livery
        if livery["violations"]:
            errors.append(
                f"薄片状 0/701 件未关闭物理（ignorePhysics != 'true'）: {livery['violations'][:10]}"
            )

    if check_cables:
        cables = _cable_report(parts_livery, geometry, cable_max_diameter, cable_min_length,
                               geom_parts=geom_parts)
        checks["cables"] = cables
        if cables["candidates"]:
            errors.append(f"细长 0/701 件疑似缆线，应改用原版 251 号件: {cables['candidates'][:10]}")

    if check_anchor_chain:
        all_parts = list(model.parts.values())
        anchor_chain = _anchor_chain_report(
            all_parts, geometry, anchor_chain_min_group, anchor_chain_max_size, STOCK_CHAIN_IDS,
            geom_parts=geom_parts,
        )
        checks["anchor_chain"] = anchor_chain
        if anchor_chain["candidates"]:
            groups = [(c["count"], c["dims_m"]) for c in anchor_chain["candidates"][:5]]
            errors.append(f"疑似用 0/701 小件堆砌锚链（应改用原版链节件）: {groups}")

    return {
        "passed": not errors,
        "file": report.get("file", label),
        "sha256": report.get("sha256"),
        "parts": report.get("parts"),
        "type_counts": report.get("type_counts"),
        "groups": len(report.get("groups", [])),
        "checks": checks,
        "violations_701": violations,
        "errors": errors,
        "game_runtime_test": False,
    }


def collect_targets(paths, recursive=True, limit=None) -> list:
    """把文件/目录参数展开成 `.na` 列表（目录默认递归）。"""
    targets = []
    for raw in paths:
        path = Path(raw)
        if path.is_file():
            targets.append(path)
        elif path.is_dir():
            pattern = "**/*.na" if recursive else "*.na"
            targets.extend(sorted(path.glob(pattern)))
    if limit is not None:
        targets = targets[: int(limit)]
    return targets


def verify_paths(paths, forward=DEFAULT_FORWARD, max_parts=None, recursive=True, limit=None, **kwargs) -> dict:
    """批量验收：Agent 算力优势的体现——一次过成百上千个存档。"""
    targets = collect_targets(paths, recursive=recursive, limit=limit)
    files = [verify_file(path, forward=forward, max_parts=max_parts, **kwargs) for path in targets]
    failed = [item["file"] for item in files if not item["passed"]]
    return {
        "passed": not failed,
        "total": len(files),
        "failed": failed,
        "files": files,
        "game_runtime_test": False,
    }
