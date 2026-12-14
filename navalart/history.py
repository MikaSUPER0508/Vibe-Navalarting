"""船只迭代版本链：识别 work/ 下的版本目录、查看历史、创建下一版记录。

仓库里有大量同舰多版本（schlieffen_v33 … v53、alaska_v2 … v39 等）。接手时
Agent 必须先知道「哪一版是当前基线、上一版记录了什么」，再动手改。

约定（与既有目录一致，不强制重命名旧目录）：
* 版本目录名形如 ``<ship>_v<major>``，可带 ``_<minor>``（如 v6_4）或描述后缀
  （如 ``_refine_20261121``）。
* 每版用 ``STATE.md`` 记录：基线、本轮要求、已落盘、续做、验收清单。
* 版本号单调递增，新版本放在 ``work/<ship>_v<N>``；当前迭代目录可在仓库根。

本模块只读取目录结构与 STATE.md，不改动任何已存在版本。
"""
from __future__ import annotations

import datetime as _dt
import re
import shutil
from pathlib import Path

CASE_RE = re.compile(
    r"^(?P<ship>.+?)_v(?P<major>\d+)(?:_(?P<minor>\d{1,2}))?(?:_(?P<suffix>.+))?$",
    re.IGNORECASE,
)

STATE_TEMPLATE = """# {ship} V{version}

- 日期：{date}
- 基线：{base}
- 本轮要求：{note}

## 已落盘

- （列出本版新增或修改的脚本、候选存档与哈希）

## 续做

- （给下一版 Agent 的下一步动作与注意事项）

## 验收

- [ ] `navalart verify <候选.na> --check-seams --check-livery --check-cables`
- [ ] `navalart compare <基线.na> <候选.na> --max-parts N --max-added N`
- [ ] `navalart render <候选.na> --out previews`
- [ ] 游戏内实测（加载、碰撞、浮力）由人类监督完成
"""


def parse_case(name: str):
    """解析目录名；不匹配版本命名时返回 ``None``。"""
    match = CASE_RE.match(name)
    if not match:
        return None
    ship = match.group("ship")
    if ship.lower() == "v":  # 避免把 v123 之类当船名
        return None
    return {
        "ship": ship.lower(),
        "ship_raw": ship,
        "major": int(match.group("major")),
        "minor": int(match.group("minor")) if match.group("minor") else None,
        "suffix": match.group("suffix"),
    }


def _state_title(case_dir: Path):
    state = case_dir / "STATE.md"
    if not state.is_file():
        return None
    try:
        for line in state.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("#"):
                return line.lstrip("#").strip()
    except OSError:
        return None
    return None


def _version_key(entry):
    return (entry["major"], entry["minor"] or 0, entry["name"].lower())


def scan(roots=None, base_dir=None):
    """扫描版本目录，返回按船分组的有序时间线。"""
    base = Path(base_dir) if base_dir else Path(__file__).resolve().parents[1]
    roots = roots or ["work", "."]
    entries = []
    seen = set()
    for root in roots:
        root_dir = base / root
        if not root_dir.is_dir():
            continue
        for child in sorted(root_dir.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            parsed = parse_case(child.name)
            if parsed is None:
                continue
            key = str(child.resolve())
            if key in seen:
                continue
            seen.add(key)
            entry = {
                "name": child.name,
                "path": str(child.relative_to(base)) if child.is_relative_to(base) else str(child),
                **parsed,
                "has_state": (child / "STATE.md").is_file(),
                "state_title": _state_title(child),
                "py_files": len(list(child.glob("*.py"))),
            }
            entries.append(entry)

    groups: dict[str, list] = {}
    for entry in entries:
        groups.setdefault(entry["ship"], []).append(entry)
    ships = []
    for ship, items in sorted(groups.items()):
        items.sort(key=_version_key)
        ships.append({
            "ship": ship,
            "count": len(items),
            "latest": items[-1]["name"],
            "versions": items,
        })
    return ships


def history(ship=None, roots=None, base_dir=None) -> dict:
    """查看版本链；指定 ``ship`` 时只返回该船。"""
    ships = scan(roots=roots, base_dir=base_dir)
    if ship:
        needle = ship.lower()
        ships = [item for item in ships if item["ship"] == needle or needle in item["ship"]]
    return {"passed": True, "count": len(ships), "ships": ships}


def latest(ship, roots=None, base_dir=None):
    """返回某船最新版本条目；找不到返回 None。"""
    result = history(ship=ship, roots=roots, base_dir=base_dir)
    if not result["ships"]:
        return None
    versions = result["ships"][0]["versions"]
    return versions[-1] if versions else None


def new_case(ship, version, note="", base="", copy_from=None, work_root="work",
             base_dir=None, date=None) -> dict:
    """创建下一版迭代目录与 STATE.md 模板（不覆盖已存在的目录）。"""
    if not ship or re.search(r"[\\/]", ship):
        raise ValueError("ship 名称不能为空且不能包含路径分隔符")
    root_dir = Path(base_dir) if base_dir else Path(__file__).resolve().parents[1]
    work_dir = root_dir / work_root
    case_dir = work_dir / f"{ship}_v{int(version)}"
    if case_dir.exists():
        raise FileExistsError(f"版本目录已存在: {case_dir}")

    work_dir.mkdir(parents=True, exist_ok=True)
    case_dir.mkdir(parents=False, exist_ok=False)
    copied = []
    if copy_from:
        source = Path(copy_from)
        if not source.is_dir():
            raise FileNotFoundError(f"copy_from 不是目录: {source}")
        for script in sorted(source.glob("*.py")):
            shutil.copy2(script, case_dir / script.name)
            copied.append(script.name)

    date_text = date or _dt.date.today().isoformat()
    state = case_dir / "STATE.md"
    state.write_text(
        STATE_TEMPLATE.format(ship=ship, version=int(version), date=date_text,
                              base=base or "（填写上一版目录与基线存档哈希）",
                              note=note or "（填写本轮要求）"),
        encoding="utf-8",
    )
    return {"passed": True, "case_dir": str(case_dir), "state": str(state),
            "copied_scripts": copied}


def check(base_dir=None, roots=None) -> dict:
    """版本链完整性检查：命名错误、同版本重名、最新版缺 STATE.md。

    * 错误（errors）：目录名含 ``_v<数字>`` 却不符合命名约定；
    * 警告（warnings）：同一船同一 major/minor 有多个后缀版本；每船最新版缺 STATE.md。
    ``passed`` 只看 errors。
    """
    base = Path(base_dir) if base_dir else Path(__file__).resolve().parents[1]
    roots = roots or ["work", "."]
    errors = []
    warnings = []
    entries = []
    for root in roots:
        root_dir = base / root
        if not root_dir.is_dir():
            continue
        for child in sorted(root_dir.iterdir()):
            if not child.is_dir() or child.name.startswith("."):
                continue
            parsed = parse_case(child.name)
            if parsed is None:
                if re.search(r"_v\d", child.name):
                    errors.append(f"命名不符合约定: {child.name}")
                continue
            entries.append((child.name, parsed, (child / "STATE.md").is_file()))

    by_version: dict[tuple, list] = {}
    by_ship: dict[str, list] = {}
    for name, parsed, has_state in entries:
        key = (parsed["ship"], parsed["major"], parsed["minor"] or 0)
        by_version.setdefault(key, []).append(name)
        by_ship.setdefault(parsed["ship"], []).append((name, parsed, has_state))
    for key, names in sorted(by_version.items()):
        if len(names) > 1:
            warnings.append(f"{key[0]} V{key[1]}" + (f".{key[2]}" if key[2] else "")
                            + f" 有多个目录: {names}")
    for ship, items in sorted(by_ship.items()):
        items.sort(key=lambda item: (item[1]["major"], item[1]["minor"] or 0, item[0]))
        latest_name, _, has_state = items[-1]
        if not has_state:
            warnings.append(f"{ship} 最新版 {latest_name} 缺少 STATE.md")
    return {"passed": not errors, "errors": errors, "warnings": warnings,
            "checked": len(entries)}
