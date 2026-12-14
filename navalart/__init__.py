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

from . import _kit

__version__ = "0.1.0"
__all__ = [
    "__version__",
    "kit",
    "inspect",
    "compare",
    "publish",
    "geometry",
    "doctor",
    "fixture_path",
    "copy_fixture",
]

#: 上游脚本定位器（``.ensure()`` / ``.scripts_dir()`` / ``.module(name)``）
kit = _kit

SAMPLE_RELATIVE = Path("samples") / "minimal.na"


def inspect(path) -> dict:
    """审计单个 ``.na``：件数、编组一致性、未知模组件是否被保留。"""
    return _kit.module("audit_na").inspect_na(path)


def compare(base, candidate, **kwargs) -> dict:
    """比对底稿与候选。关键字参数与 ``audit_na.compare_na`` 完全一致。"""
    return _kit.module("audit_na").compare_na(base, candidate, **kwargs)


def publish(candidate, target, expected_sha256, backup_dir, companions=()) -> dict:
    """备份 + 原子替换现场存档。要求调用方先记录 ``expected_sha256``。"""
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
    check("audit bundled fixture", sample_audit)

    return {
        "passed": all(item["ok"] for item in checks),
        "version": __version__,
        "checks": checks,
        "game_runtime_test": False,
    }
