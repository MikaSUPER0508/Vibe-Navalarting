"""原版零件放置的契约测试（查询、模板、生成、追加）。"""
from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

import navalart
from navalart import cli, parts, stock


def test_search_by_purpose():
    result = parts.search(purpose="锚与系泊", limit=None)
    assert result["matched"] > 20
    assert all("锚与系泊" in (item["purpose"] or "") for item in result["items"])
    assert any(item["id"] == 163 for item in result["items"])


def test_scaled_size_uses_catalog_defaults():
    size = stock.scaled_size(800, (2, 1, 1))
    assert size["y"] == pytest.approx(1.05)
    assert size["z"] == pytest.approx(1.05)
    assert size["x"] == pytest.approx(0.043302 * 2)
    assert stock.scaled_size(0)["x"] is None


def test_make_and_append_stock_part(tmp_path):
    base = navalart.copy_fixture(tmp_path / "base.na")
    out = tmp_path / "out.na"
    element = stock.make(1148, 90001, position=(1, 2, 3), color="687C88", armor=20)
    assert element.get("id") == "1148"
    assert element.find("position").get("y") == "2"
    stock.append(base, [element], out)
    report = navalart.summary(out)
    assert report["passed"] is True
    assert report["type_counts"] == {"0": 1, "1148": 1}


def test_template_preserves_functional_children(tmp_path):
    template_save = tmp_path / "with_rope.na"
    template_save.write_text(
        "<?xml version='1.0' encoding='utf-8'?><root><ship>"
        "<part id='251' instanceId='1'><rope diameter='0.01' sides='12' "
        "startX='0' startY='0' startZ='0' endX='1' endY='1' endZ='1' />"
        "<position x='0' y='0' z='0' /><rotation x='0' y='0' z='0' />"
        "<scale x='1' y='1' z='1' /><color hex='717C83' gloss='0' />"
        "<armor value='10' /></part></ship></root>",
        encoding="utf-8",
    )
    extracted = stock.extract_template(template_save, 251)
    assert extracted.find("rope") is not None
    element = stock.make(251, 90002, template=template_save, position=(0, 1, 0))
    rope = element.find("rope")
    assert rope is not None and rope.get("diameter") == "0.01"
    out = tmp_path / "rope_out.na"
    stock.append(template_save, [element], out)
    report = navalart.summary(out)
    assert report["passed"] is True
    assert report["type_counts"] == {"251": 2}


def test_append_rejects_duplicate_instance_id(tmp_path):
    base = navalart.copy_fixture(tmp_path / "base.na")
    element = stock.make(1148, 2)  # 2 已被 0 号件占用
    with pytest.raises(ValueError):
        stock.append(base, [element], tmp_path / "dup.na")
    assert not (tmp_path / "dup.na").exists()


def test_parametric_part_is_rejected():
    with pytest.raises(ValueError):
        stock.make(0, 12345)


def test_unknown_id_allowed_only_with_template(tmp_path):
    with pytest.raises(ValueError):
        stock.make(306, 90005)
    template_save = tmp_path / "with_306.na"
    template_save.write_text(
        "<?xml version='1.0' encoding='utf-8'?><root><ship>"
        "<part id='306' instanceId='1'><position x='0' y='0' z='0' />"
        "<rotation x='0' y='0' z='0' /><scale x='1' y='1' z='1' />"
        "<color hex='838383' gloss='0' /><armor value='20' /></part></ship></root>",
        encoding="utf-8",
    )
    element = stock.make(306, 90005, template=template_save, position=(2, 0, 0))
    assert element.get("id") == "306"
    out = tmp_path / "out306.na"
    stock.append(template_save, [element], out)
    assert navalart.summary(out)["type_counts"] == {"306": 2}


def test_functional_part_requires_template_or_extra_children():
    with pytest.raises(ValueError):
        stock.make(251, 90003)


def test_cli_place(tmp_path, capsys):
    base = navalart.copy_fixture(tmp_path / "base.na")
    out = tmp_path / "out.na"
    code = cli.main(["place", str(base), str(out), "--id", "1148",
                              "--instance-id", "90001", "--position", "0", "1", "2"])
    assert code == 0
    assert navalart.summary(out)["type_counts"] == {"0": 1, "1148": 1}
    capsys.readouterr()


def test_place_auto_id_group_and_overwrite(tmp_path, capsys):
    import json
    import xml.etree.ElementTree as ET

    base = navalart.copy_fixture(tmp_path / "base.na")
    out = tmp_path / "out_auto.na"
    # minimal.na 含 instanceId=2，自动分配应为 3
    code = cli.main(["place", str(base), str(out), "--id", "1148", "--group", "deck_fittings"])
    assert code == 0
    rep = json.loads(capsys.readouterr().out)
    assert rep["instance_id"] == 3
    root = ET.parse(out).getroot()
    groups = {g.get("name"): g.get("ids") for g in root.findall("./ship/partGroups/group")}
    assert groups["deck_fittings"] == "3"

    # overwrite=True 允许覆盖已有输出
    code2 = cli.main(["place", str(base), str(out), "--id", "1148", "--overwrite"])
    assert code2 == 0
    capsys.readouterr()


def test_make_cable_251_builds_valid_rope_part(tmp_path):
    base = navalart.copy_fixture(tmp_path / "base.na")
    cable = stock.make_cable_251(100, (0, 4, 5), (2, 4.5, 6), diameter=0.04, sides=12)
    assert cable.get("id") == "251"
    rope = cable.find("rope")
    assert rope is not None
    assert rope.get("startX") == "0" and rope.get("endX") == "2"
    assert rope.get("diameter") == "0.04" and rope.get("sides") == "12"
    out = tmp_path / "with_cable.na"
    stock.append(base, [cable], out, group="rigging")
    summary = navalart.summary(out)
    assert summary["passed"] is True
    assert summary["type_counts"] == {"0": 1, "251": 1}
