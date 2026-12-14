"""批量流水线：多存档并行验收 / 多 OBJ 并行放样，汇总为单一报告。

Agent 的算力优势在于批量。``verify_many`` 与 ``loft_many`` 用进程池并行，
返回统一结构的报告：``passed`` 是唯一判据，``failed`` 列出未通过项。
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import verify as _verify


def _default_workers(workers):
    if workers is not None:
        return max(1, int(workers))
    return min(8, os.cpu_count() or 1)


def _verify_job(item):
    path, kwargs = item
    from . import verify

    try:
        return verify.verify_file(path, **kwargs)
    except Exception as exc:  # noqa: BLE001 - 批处理里单个文件失败不应终止整批
        return {"passed": False, "file": str(path),
                "errors": [f"{type(exc).__name__}: {exc}"], "game_runtime_test": False}


def _loft_job(item):
    obj, out, kwargs = item
    from . import loft

    try:
        report = loft.build_from_obj(obj, out, **kwargs)
        report.setdefault("source", str(obj))
        return report
    except Exception as exc:  # noqa: BLE001
        return {"passed": False, "source": str(obj), "out": str(out),
                "errors": [f"{type(exc).__name__}: {exc}"], "game_runtime_test": False}


def _loft_any_job(item):
    """与 ``_loft_job`` 相同，但支持「输出已存在则拒绝」的占位项。"""
    obj, target, kwargs = item
    if target is None:
        return {"passed": False, "source": str(obj), "errors": ["输出已存在，拒绝覆盖"],
                "game_runtime_test": False}
    return _loft_job((obj, target, kwargs))


def _run(func, items, workers):
    if workers <= 1 or len(items) <= 1:
        return [func(item) for item in items]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(func, items))


def verify_many(paths, workers=None, recursive=True, limit=None, **kwargs) -> dict:
    """并行验收多个文件/目录；返回汇总报告。"""
    targets = _verify.collect_targets(paths, recursive=recursive, limit=limit)
    count = _default_workers(workers)
    items = [(str(target), kwargs) for target in targets]
    files = _run(_verify_job, items, count)
    failed = [item["file"] for item in files if not item["passed"]]
    return {
        "passed": not failed,
        "total": len(files),
        "failed": failed,
        "workers": count,
        "files": files,
        "game_runtime_test": False,
    }


def loft_many(source_dir, out_dir, pattern="*.obj", workers=None, **kwargs) -> dict:
    """把目录下所有 OBJ 并行放样到输出目录（每个 OBJ 生成一个同名 .na）。"""
    source_root = Path(source_dir)
    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    objs = sorted(source_root.rglob(pattern))
    count = _default_workers(workers)
    items = []
    for obj in objs:
        target = out_root / (obj.stem + ".na")
        if target.exists():
            items.append((obj, None, kwargs))
        else:
            items.append((obj, target, kwargs))

    files = _run(_loft_any_job, items, count)
    failed = [item.get("source") or item.get("out") for item in files if not item["passed"]]
    return {
        "passed": not failed,
        "total": len(files),
        "failed": failed,
        "workers": count,
        "out_dir": str(out_root),
        "files": files,
        "game_runtime_test": False,
    }
