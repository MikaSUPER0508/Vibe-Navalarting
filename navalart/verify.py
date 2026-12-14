"""离线验收闸门：结构审计 + 701 ABCD 朝向与体积 + 件数上限。

面向 Agent 造船的「一锤定音」检查：`audit_na` 只管结构，701 的朝向与体积必须用
实际世界网格回读才能判定。本模块把这些合进一个 JSON 报告，`passed` 是唯一判据。

范围边界：
* 只校验结构、701 朝向/体积、件数上限——不校验游戏内加载、碰撞、浮力、材质。
* 跨件接缝的顶点吸附检查需要两两配对，成本较高，本模块暂不扫描；
  701 吸附规则仍由建模流程保证（`0.001 m`），可用 `navalart compare` 核对改动范围。
"""
from __future__ import annotations

from pathlib import Path

from . import _kit

DEFAULT_FORWARD = (0.0, 0.0, 1.0)


def _check_701(part, geometry, forward, tolerance=1e-9) -> dict:
    """回读一个 701 件：ABCD 朝前、平均前向坐标大于对侧、体积为正，且 AB 在上、CD 在下。"""
    import numpy as np

    instance_id = int(part.get("instanceId"))
    try:
        vertices, faces = geometry.mesh(part)
    except ValueError as exc:
        return {
            "instanceId": instance_id,
            "ok": False,
            "errors": [str(exc)],
        }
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

    return {
        "instanceId": instance_id,
        "ok": not errors,
        "forward_delta": forward_delta,
        "front_normal_forward": float(front_normal @ forward_vector),
        "signed_volume": signed_volume,
        "ordering": ordering,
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


def verify_file(path, forward=DEFAULT_FORWARD, max_parts=None) -> dict:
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
    checked = [_check_701(part, geometry, forward) for part in parts_701]
    violations = [item for item in checked if not item["ok"]]
    ordering_violations = sum(
        1 for item in checked if (item.get("ordering") or {}).get("ok") is False
    )
    for item in violations:
        errors.append(f"701 instanceId={item['instanceId']}: " + "；".join(item["errors"]))

    return {
        "passed": not errors,
        "file": report.get("file", label),
        "sha256": report.get("sha256"),
        "parts": report.get("parts"),
        "type_counts": report.get("type_counts"),
        "groups": len(report.get("groups", [])),
        "checks": {
            "audit": report.get("passed", False),
            "max_parts": max_parts is None or report.get("parts", 0) <= max_parts,
            "orientation_701": {"checked": len(checked), "violations": len(violations)},
            "ordering_701": {"checked": len(checked), "violations": ordering_violations},
        },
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


def verify_paths(paths, forward=DEFAULT_FORWARD, max_parts=None, recursive=True, limit=None) -> dict:
    """批量验收：Agent 算力优势的体现——一次过成百上千个存档。"""
    targets = collect_targets(paths, recursive=recursive, limit=limit)
    files = [verify_file(path, forward=forward, max_parts=max_parts) for path in targets]
    failed = [item["file"] for item in files if not item["passed"]]
    return {
        "passed": not failed,
        "total": len(files),
        "failed": failed,
        "files": files,
        "game_runtime_test": False,
    }
