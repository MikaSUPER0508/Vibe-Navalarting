"""定位本机 NavalArt 安装并核对核心文件。

用途：渲染与离线模拟都需要游戏本体提供的两类数据。

* ``NavalArt_Data/Managed/Assembly-CSharp.dll`` —— 玩法逻辑（伤害、装甲求解、零件类）。
* ``NavalArt_Data/resources.assets`` —— ``parts/`` 预制件与网格，构件索引即由此导出。

设计约束：**没有装游戏的机器（例如 CI）必须优雅降级**。所有查询函数在找不到
安装时返回 ``None`` 或 ``passed: false`` 的报告，不抛异常，让上游 Agent 用同一条
分支处理。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path

APP_ID = "842780"
ENV_OVERRIDE = "NAVALART_INSTALL"

#: 核心文件（相对安装根目录）
CORE_FILES = {
    "assembly": Path("NavalArt_Data") / "Managed" / "Assembly-CSharp.dll",
    "resources": Path("NavalArt_Data") / "resources.assets",
    "app_info": Path("NavalArt_Data") / "app.info",
}

#: 这些目录名用于在 Steam 库中定位游戏
GAME_DIR = "NavalArt"
_MANIFEST = f"appmanifest_{APP_ID}.acf"
_PATH_RE = re.compile(r'"path"\s+"([^"]+)"')
_BUILDID_RE = re.compile(r'"buildid"\s+"(\d+)"')


def steam_roots() -> list:
    """返回本机可能是 Steam 根目录的路径（注册表优先，其次常见位置）。"""
    roots = []
    try:
        import winreg  # noqa: PLC0415 - 仅 Windows 存在

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            value, _ = winreg.QueryValueEx(key, "SteamPath")
            if value:
                roots.append(Path(value))
    except (ImportError, OSError):
        pass
    for base in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam", r"D:\Steam", r"E:\Steam"):
        roots.append(Path(base))
    return roots


def library_roots() -> list:
    """解析 ``steamapps/libraryfolders.vdf``，返回所有 Steam 库目录。"""
    found = []
    for root in steam_roots():
        vdf = root / "steamapps" / "libraryfolders.vdf"
        if not vdf.is_file():
            continue
        try:
            text = vdf.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in _PATH_RE.finditer(text):
            candidate = Path(match.group(1).replace("\\\\", "\\"))
            if candidate not in found:
                found.append(candidate)
        if root not in found:
            found.append(root)
    return found


def find_install(explicit=None):
    """定位 NavalArt 安装目录；找不到返回 ``None``。

    优先级：``explicit`` 参数 → ``NAVALART_INSTALL`` 环境变量 → Steam 库扫描。
    一旦显式指定（参数或环境变量），就**只**认它，不再回退扫描——否则在装了
    游戏的开发机上，"路径写错"会被悄悄掩盖成"用另一份安装"。
    """
    if explicit:
        candidates = [Path(explicit)]
    elif os.environ.get(ENV_OVERRIDE):
        candidates = [Path(os.environ[ENV_OVERRIDE])]
    else:
        candidates = [
            library / "steamapps" / "common" / GAME_DIR for library in library_roots()
        ]

    for candidate in candidates:
        if (candidate / CORE_FILES["assembly"]).is_file():
            return candidate.resolve()
    return None


def build_id(install) -> str | None:
    """从 Steam 清单读取 buildid（取第一条，嵌套的 depot 记录在之后）。"""
    install = Path(install)
    for parent in install.parents:
        manifest = parent / _MANIFEST
        if manifest.is_file():
            text = manifest.read_text(encoding="utf-8", errors="replace")
            match = _BUILDID_RE.search(text)
            if match:
                return match.group(1)
    return None


def _digest(path: Path, chunk: int = 1 << 20) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(chunk):
            sha.update(block)
    return sha.hexdigest()


def info(install=None, hashes: bool = False) -> dict:
    """汇总安装信息；未安装时返回 ``passed: false`` 而不抛异常。"""
    root = find_install(install)
    if root is None:
        return {
            "passed": False,
            "install": None,
            "errors": ["未找到 NavalArt 安装；可用 NAVALART_INSTALL 或 --install 指定"],
            "searched": [str(p) for p in library_roots()],
            "game_runtime_test": False,
        }

    files = []
    missing = []
    for key, relative in CORE_FILES.items():
        path = root / relative
        if not path.is_file():
            missing.append(str(relative))
            files.append({"key": key, "path": str(path), "present": False})
            continue
        record = {
            "key": key,
            "path": str(path),
            "present": True,
            "size": path.stat().st_size,
        }
        if hashes:
            record["sha256"] = _digest(path)
        files.append(record)

    return {
        "passed": not missing,
        "install": str(root),
        "build_id": build_id(root),
        "files": files,
        "missing": missing,
        "game_runtime_test": False,
    }


def app_info(install=None) -> dict:
    """读出 ``app.info``（厂商与产品名），便于核对不是别的 Unity 游戏。"""
    root = find_install(install)
    if root is None:
        return {"passed": False, "errors": ["未找到 NavalArt 安装"]}
    path = root / CORE_FILES["app_info"]
    if not path.is_file():
        return {"passed": False, "errors": [f"缺少 {CORE_FILES['app_info']}"]}
    lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
    return {"passed": True, "lines": lines}


def dumps(report: dict) -> str:
    return json.dumps(report, ensure_ascii=False, indent=2)
