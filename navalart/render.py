"""调用本机 Blender 渲染 `.na`（0 / 701 原生几何）。

上游 ``scripts/render_na.py`` 必须在 Blender 里运行（``import bpy``）。本模块只负责
定位 Blender、拼命令行、收集产物，不重写渲染逻辑。

未安装 Blender 时返回 ``passed: false`` 报告，不抛异常——CI 上没有 Blender。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from . import _kit, game

ENV_BLENDER = "NAVALART_BLENDER"


def find_blender(explicit=None):
    """定位 blender 可执行文件；找不到返回 ``None``。

    顺序：``explicit`` → ``NAVALART_BLENDER`` → PATH 中的 ``blender`` →
    Steam 库的 ``common/Blender``（本机安装常见位置）。
    """
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get(ENV_BLENDER)
    if env:
        candidates.append(Path(env))

    if not explicit and not env:
        from shutil import which

        found = which("blender")
        if found:
            candidates.append(Path(found))
        for library in game.library_roots():
            candidates.append(library / "steamapps" / "common" / "Blender" / "blender.exe")

    for candidate in candidates:
        if candidate and candidate.is_file():
            return candidate.resolve()
    return None


def render(path, out_dir, views_json=None, prefix="view", save_blend=False,
           blender=None, timeout=600) -> dict:
    """用 Blender 后台渲染，返回 JSON 报告。"""
    import subprocess

    source = Path(path).resolve()
    target = Path(out_dir).resolve()
    if not source.is_file():
        return {"passed": False, "errors": [f"找不到存档 {source}"],
                "game_runtime_test": False}

    executable = find_blender(blender)
    if executable is None:
        return {
            "passed": False,
            "errors": ["未找到 Blender；用 NAVALART_BLENDER 或 --blender 指定 blender 可执行文件"],
            "game_runtime_test": False,
        }

    script = _kit.scripts_dir() / "render_na.py"
    command = [
        str(executable), "-b", "--python", str(script), "--",
        "--file", str(source), "--out", str(target), "--prefix", prefix,
    ]
    if views_json:
        command += ["--views-json", str(Path(views_json).resolve())]
    if save_blend:
        command += ["--save-blend"]

    completed = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout,
    )
    previews = sorted(
        p.name for p in target.glob(f"{prefix}*.png")
    ) if target.is_dir() else []
    return {
        "passed": completed.returncode == 0,
        "returncode": completed.returncode,
        "blender": str(executable),
        "out_dir": str(target),
        "previews": previews,
        "stdout_tail": completed.stdout.splitlines()[-5:],
        "stderr_tail": completed.stderr.splitlines()[-5:],
        "game_runtime_test": False,
    }


def dumps(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
