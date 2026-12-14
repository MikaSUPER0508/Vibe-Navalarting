"""定位仓库内附带的 NavalArt 脚本包，并把它变成可导入的模块。

上游脚本（audit_na / publish_na / native_geometry ...）采用「脚本目录即模块目录」
的扁平导入方式（``from audit_na import ...``），因此这里把该目录插入 ``sys.path``
后再惰性导入。这样可以保持单一事实来源，不在包内复制一份实现。
"""
from __future__ import annotations

import importlib
import os
import sys
from pathlib import Path

KIT_RELATIVE = Path("NavalArt_Agent_Kit") / "navalart-native-shipwright"
ENV_OVERRIDE = "NAVALART_KIT_SCRIPTS"


def _candidates():
    override = os.environ.get(ENV_OVERRIDE)
    if override:
        yield Path(override).expanduser()
    for base in Path(__file__).resolve().parents:
        yield base / KIT_RELATIVE / "scripts"


def scripts_dir() -> Path:
    """返回上游脚本目录。找不到时抛出 FileNotFoundError，并说明可用的覆盖方式。"""
    for candidate in _candidates():
        if (candidate / "audit_na.py").is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "定位不到 NavalArt 脚本目录。请设置环境变量 "
        f"{ENV_OVERRIDE}=<path-to>/navalart-native-shipwright/scripts"
    )


def ensure() -> Path:
    """把脚本目录放到 sys.path 最前面（幂等）。"""
    target = scripts_dir()
    entry = str(target)
    if entry in sys.path:
        sys.path.remove(entry)
    sys.path.insert(0, entry)
    return target


def module(name: str):
    """导入脚本目录下的模块，例如 ``module("audit_na")``。"""
    ensure()
    return importlib.import_module(name)
