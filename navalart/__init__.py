"""Vibe-Navalarting：NavalArt 存档与原生零件的离线工具入口。

给其他 Agent 用的稳定接口：不需要知道上游脚本目录结构，也不需要拼接
``sys.path``，直接调用下面这些函数即可。

示例
----
>>> import navalart
>>> navalart.inspect("samples/minimal.na")["passed"]
True
>>> navalart.kit.scripts_dir()          # 上游脚本位置
PosixPath('.../navalart-native-shipwright/scripts')
"""
from __future__ import annotations

import platform
import shutil
import sys
from pathlib import Path

from . import _kit, acceptance, batch, game, history, loft, parts, render, samples, sim, stock, verify

__version__ = "0.1.0"
__all__ = [
    "__version__",
    "kit",
    "parts",
    "game",
    "render",
    "sim",
    "verify",
    "samples",
    "loft",
    "batch",
    "history",
    "acceptance",
    "stock",
    "inspect",
    "summary",
    "compare",
    "publish",
    "geometry",
    "doctor",
    "fixture_path",
    "copy_fixture",
    "sample_preset",
]

#: 上游脚本定位器（``.ensure()`` / ``.scripts_dir()`` / ``.module(name)``）
kit = _kit

SAMPLE_RELATIVE = Path("samples") / "minimal.na"

#: ``navalart sample --preset`` 支持的内置样例
SAMPLE_PRESETS = {
    "minimal": "minimal.na",   # 单个 0 号可调船体
    "seam701": "seam701.na",   # 两个 701 件共享截面，ABCD 朝前、接缝 ≤ 1mm
    "freeform1669": "freeform1669.na",  # 一个 1669 自由船体（真实存档提取）
}


def inspect(path) -> dict:
    """审计单个 ``.na``：件数、编组一致性、未知模组件是否被保留。"""
    return _kit.module("audit_na").inspect_na(path)


def summary(path) -> dict:
    """把审计报告投影成「接手陌生存档」所需的精简摘要。

    只保留定向用的字段，不改变任何判定语义——``passed`` 与 ``audit`` 完全一致。
    与 ``inspect`` 的区别：本函数是**总函数**，路径不存在或 XML 非法时也返回
    ``passed: false`` 的报告，而不是抛异常，便于 Agent 无分支处理。
    """
    try:
        report = inspect(path)
    except Exception as exc:  # noqa: BLE001 - 定向接口不该让调用方面对异常分支
        return {
            "passed": False,
            "file": str(path),
            "errors": [f"{type(exc).__name__}: {exc}"],
            "game_runtime_test": False,
        }
    keep = (
        "passed", "file", "sha256", "parts", "unique_instance_ids", "type_counts",
        "groups", "ungrouped_parts", "warnings", "errors",
    )
    projected = {key: report.get(key) for key in keep}
    projected["game_runtime_test"] = False
    return projected


def compare(base, candidate, **kwargs) -> dict:
    """比对底稿与候选。关键字参数与 ``audit_na.compare_na`` 完全一致。"""
    return _kit.module("audit_na").compare_na(base, candidate, **kwargs)


def publish(candidate, target, expected_sha256, backup_dir, companions=(), *,
            verify_candidate=True, verify_kwargs=None) -> dict:
    """备份 + 原子替换现场存档。要求调用方先记录 ``expected_sha256``。

    默认先通过 ``navalart.verify.verify_file`` 闸门（结构 + 701 朝向/上下/体积）；
    确需跳过时显式传 ``verify_candidate=False``。
    """
    if verify_candidate:
        report = verify.verify_file(candidate, **(verify_kwargs or {}))
        if not report.get("passed"):
            audit_err = _kit.module("audit_na").AuditError
            raise audit_err("Candidate failed verify gate: " + "; ".join(report.get("errors", [])))
    return _kit.module("publish_na").publish(
        candidate, target, expected_sha256, backup_dir, companions
    )


def geometry():
    """返回 ``native_geometry`` 模块（世界坐标变换、网格、体积计算）。"""
    return _kit.module("native_geometry")


def fixture_path() -> Path:
    """仓库自带样例存档的路径（只读，不要就地修改）。"""
    for base in Path(__file__).resolve().parents:
        candidate = base / SAMPLE_RELATIVE
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(f"找不到 {SAMPLE_RELATIVE}")


def copy_fixture(out) -> Path:
    """把样例存档复制到指定位置，供试验或对比使用。"""
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(fixture_path(), target)
    return target.resolve()


def _sample_file(preset: str) -> Path:
    name = SAMPLE_PRESETS.get(preset)
    if name is None:
        raise ValueError(f"未知样例 preset: {preset}（可选: {', '.join(SAMPLE_PRESETS)}）")
    for base in Path(__file__).resolve().parents:
        candidate = base / "samples" / name
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(f"找不到样例 samples/{name}")


def sample_preset(preset: str = "minimal", out="sample.na") -> Path:
    """按 preset 复制内置样例；``seam701`` 缺失时就地生成。

    ``seam701`` 依赖上游 ``demo_701`` 构造器，生成结果与仓库内文件逐字节一致，
    因此这里的回退路径不会引入不可复现的差异。
    """
    target = Path(out)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        source = _sample_file(preset)
        shutil.copyfile(source, target)
    except FileNotFoundError:
        if preset != "seam701":
            raise
        samples.build_seam701(target)
    return target.resolve()


def doctor() -> dict:
    """环境自检：给 Agent 一个可以放心开工的判据。"""
    checks: list[dict] = []

    def check(name, fn):
        try:
            checks.append({"name": name, "ok": True, "detail": fn()})
        except Exception as exc:  # noqa: BLE001 - 自检要收集所有失败
            checks.append({"name": name, "ok": False, "detail": f"{type(exc).__name__}: {exc}"})

    def python_version():
        if sys.version_info < (3, 11):
            raise RuntimeError("需要 Python >= 3.11")
        return platform.python_version()

    def numpy_version():
        import numpy

        return numpy.__version__

    def sample_audit():
        sample = fixture_path()
        report = inspect(sample)
        if not report.get("passed"):
            raise RuntimeError(f"样例存档未通过审计: {report.get('errors')}")
        return f"{sample.name}: {report.get('parts')} parts"

    check("python>=3.11", python_version)
    check("kit.scripts_dir", lambda: str(_kit.scripts_dir()))
    check("import audit_na", lambda: _kit.module("audit_na").__name__)
    check("import publish_na", lambda: _kit.module("publish_na").__name__)
    check("import native_geometry", lambda: _kit.module("native_geometry").__name__)
    check("import numpy", numpy_version)

    def parts_catalog():
        records = parts.load_parts()
        if not records:
            raise RuntimeError("构件索引为空")
        return f"{len(records)} parts from {parts.catalog_path().name}"

    check("load parts catalog", parts_catalog)

    def game_install():
        root = game.find_install()
        return str(root) if root else "未安装（可选，不影响离线验证）"

    check("game install (optional)", game_install)

    def blender_available():
        executable = render.find_blender()
        return str(executable) if executable else "未安装（可选，仅影响离线渲染）"

    check("blender (optional)", blender_available)
    check("audit bundled fixture", sample_audit)

    return {
        "passed": all(item["ok"] for item in checks),
        "version": __version__,
        "checks": checks,
        "game_runtime_test": False,
    }
