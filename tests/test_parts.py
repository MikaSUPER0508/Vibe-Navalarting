"""构件索引相关测试（CSV 带 BOM、空尺寸、隐藏件、检索语义）。"""
from __future__ import annotations

import pytest

from navalart import parts


def test_catalog_is_readable_despite_bom():
    path = parts.catalog_path()
    assert path.is_file()
    records = parts.load_parts()
    # 667 行数据 = 664 原版建造件 + 3 个隐藏兼容件（1 / 85 / 201）
    assert len(records) == 667


def test_column_names_are_not_polluted_by_bom():
    record = parts.get(0)
    assert record is not None
    assert record["id"] == 0
    assert record["name_zh"] == "可调节船体"
    assert "原版ID" in record["raw"]  # 不含 \ufeff 前缀


def test_generated_mesh_parts_report_null_sizes():
    # 0 号由存档参数生成网格，尺寸列留空 -> None，不能变成 0
    record = parts.get(0)
    assert record["size"]["x"]["min"] is None
    assert record["size"]["x"]["span"] is None


def test_stock_part_has_real_geometry():
    record = parts.get(2)  # 三分之一船体
    assert record["size"]["x"]["span"] == pytest.approx(3.0, abs=1e-3)
    assert record["collider_type"] == "BoxCollider"
    assert isinstance(record["collider_aabb"], list)


def test_hidden_compat_parts_are_categorised():
    for part_id in (1, 85, 201):
        record = parts.get(part_id)
        assert record is not None, part_id
        assert "隐藏" in (record["category"] or "") or "隐藏" in (record["scope"] or "")


def test_search_by_id_is_exact():
    result = parts.search("1669")
    assert result["passed"] is True
    assert [item["id"] for item in result["items"]] == [1669]


def test_search_by_chinese_name():
    result = parts.search("船体", limit=5)
    assert result["matched"] > 0
    assert all("船体" in (i["name_zh"] or "") or "船体" in (i["purpose"] or "") for i in result["items"])


def test_search_respects_limit_and_reports_total():
    result = parts.search(limit=3)
    assert result["returned"] == 3
    assert result["total"] == 667
    assert result["matched"] == 667


def test_category_filter():
    result = parts.search(category="Hull", limit=5)
    assert result["matched"] > 0
    assert all("hull" in (i["category"] or "").casefold() for i in result["items"])


def test_missing_id_returns_none():
    assert parts.get(999999) is None
