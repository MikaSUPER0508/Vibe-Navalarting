"""构件目录：查询 NavalArt 原版建造件索引。

数据源是仓库根目录的 `Navalart_Stock_Construction_Parts.csv`（664 个原版建造件
+ 3 个隐藏兼容件），由 `resources.assets` 的 `parts/` 预制件目录导出。

注意两点实测事实：
* 该 CSV 带 UTF-8 BOM，必须用 ``utf-8-sig`` 读取，否则首列名会变成
  ``\\ufeff原版ID``。
* 0 / 701 / 1669 等由存档参数生成网格的件，尺寸列为空，应输出 ``None``
  而不是 0——0 会被误读成「尺寸为零」。
"""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

CATALOG_RELATIVE = Path("Navalart_Stock_Construction_Parts.csv")
KIT_CATALOG_RELATIVE = (
    Path("NavalArt_Agent_Kit")
    / "navalart-native-shipwright"
    / "references"
    / "project"
    / "Navalart_Stock_Construction_Parts.csv"
)

#: 中文表头 -> 稳定英文键
_COLUMNS = {
    "原版ID": "id",
    "中文名称": "name_zh",
    "英文名称": "name_en",
    "项目用途": "purpose",
    "游戏分类": "category",
    "索引范围": "scope",
    "资源路径": "asset_path",
    "预制件序列化id": "serialized_id",
    "基础件ID": "base_id",
    "网格来源": "mesh_source",
    "碰撞体类型": "collider_type",
    "BoxCollider局部AABB_JSON": "collider_aabb",
    "脚本组件": "script_components",
    "网格名称": "mesh_name",
}

_AXES = ("x", "y", "z")


def catalog_path() -> Path:
    """返回构件索引 CSV 的路径（优先根目录，回退技能包副本）。"""
    for base in Path(__file__).resolve().parents:
        for relative in (CATALOG_RELATIVE, KIT_CATALOG_RELATIVE):
            candidate = base / relative
            if candidate.is_file():
                return candidate.resolve()
    raise FileNotFoundError(f"找不到构件索引 {CATALOG_RELATIVE}")


def _int(value):
    text = (value or "").strip()
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _float(value):
    text = (value or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _aabb(value):
    text = (value or "").strip()
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _normalize(row: dict) -> dict:
    record = {"raw": dict(row)}
    for zh, key in _COLUMNS.items():
        value = (row.get(zh) or "").strip()
        if key in ("id", "serialized_id", "base_id"):
            record[key] = _int(value)
        elif key == "collider_aabb":
            record[key] = _aabb(value)
        else:
            record[key] = value or None

    record["size"] = {
        axis: {
            "min": _float(row.get(f"{axis.upper()}最小_m")),
            "max": _float(row.get(f"{axis.upper()}最大_m")),
            "span": _float(row.get(f"{axis.upper()}跨度_m")),
        }
        for axis in _AXES
    }
    return record


@lru_cache(maxsize=4)
def _load_cached(path: str) -> tuple:
    records = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if not (row.get("原版ID") or "").strip():
                continue
            records.append(_normalize(row))
    records.sort(key=lambda item: (item["id"] is None, item["id"]))
    return tuple(records)


def load_parts(path=None) -> tuple:
    """返回全部构件记录（按原版 ID 升序的元组）。"""
    return _load_cached(str(path or catalog_path()))


def get(part_id: int, path=None):
    """按原版 ID 精确取一条记录；不存在返回 ``None``。"""
    for record in load_parts(path):
        if record["id"] == part_id:
            return record
    return None


def search(query=None, category=None, purpose=None, limit=20, path=None) -> dict:
    """按关键字/分类检索构件。

    ``query`` 会匹配原版 ID、中英文名、用途与资源路径；纯数字时优先精确命中 ID。
    ``category`` 为子串匹配（例如 ``Hull``、``隐藏``）。
    ``purpose`` 按「项目用途」子串匹配（例如 ``锚与系泊``、``栏杆``、``围板与挡浪结构``）。
    """
    records = list(load_parts(path))
    total = len(records)

    if query:
        needle = str(query).strip()
        lowered = needle.casefold()
        digits = needle.isdigit()
        matched = []
        for record in records:
            if digits and record["id"] == int(needle):
                matched.append(record)
                continue
            haystacks = (
                record.get("name_zh") or "",
                record.get("name_en") or "",
                record.get("purpose") or "",
                record.get("asset_path") or "",
            )
            if any(lowered in text.casefold() for text in haystacks):
                matched.append(record)
        records = matched

    if category:
        needle = str(category).casefold()
        records = [r for r in records if needle in (r.get("category") or "").casefold()]

    if purpose:
        needle = str(purpose).casefold()
        records = [r for r in records if needle in (r.get("purpose") or "").casefold()]

    matched_count = len(records)
    if limit is not None:
        records = records[: int(limit)]

    return {
        "passed": True,
        "total": total,
        "matched": matched_count,
        "returned": len(records),
        "items": records,
    }
