"""模拟公式的契约测试：数值必须与 `Navalart_Project_Notes.md` 的算例一致。"""
from __future__ import annotations

import math

import pytest

from navalart import sim


def test_effective_armor_examples():
    assert sim.effective_armor_mm(100, 0) == pytest.approx(100)
    assert sim.effective_armor_mm(100, 60) == pytest.approx(200)
    # cos(85°) < 0.33，被下限截断，等效为标称值的 3.03 倍
    assert sim.effective_armor_mm(100, 85) == pytest.approx(100 / 0.33)
    assert sim.effective_armor_mm(100, 85) == pytest.approx(303.03, abs=0.01)


def test_ap_penetration_is_monotonic_in_speed():
    slow = sim.ap_penetration_mm(1000, 406, 500)
    fast = sim.ap_penetration_mm(1000, 406, 700)
    assert fast > slow > 0


def test_ap_after_armor_matches_project_notes_example():
    # 穿深 400 mm 遇等效装甲 200 mm：剩余弹速约 73.0%，下一层可用穿深约 283 mm
    result = sim.ap_after_armor(400, 200)
    assert result["penetrates"] is True
    assert result["velocity_ratio"] == pytest.approx(0.730, abs=0.002)
    assert result["penetration_after_mm"] == pytest.approx(283, abs=1.0)


def test_ap_does_not_penetrate_equal_or_thicker_armor():
    assert sim.ap_after_armor(400, 400)["penetrates"] is False
    assert sim.ap_after_armor(400, 500)["penetrates"] is False


def test_fuse_threshold_examples():
    # 406 mm 口径的 20% 阈值为 81.2 mm
    assert sim.ap_fuse(406, 81.2)["triggers"] is False   # 严格大于
    assert sim.ap_fuse(406, 81.3)["triggers"] is True
    assert sim.ap_fuse(406, 81.3)["delay_s"] == pytest.approx(0.035)


def test_torpedo_radius_examples():
    # 舰射 damage=10000 -> D=24000 -> R=10.07 m
    assert sim.torpedo_radius_m(24000) == pytest.approx(10.07, abs=0.01)
    # 空投 damage=10000 -> D=10000 -> R=6.50 m
    assert sim.torpedo_radius_m(10000) == pytest.approx(6.50, abs=0.01)


def test_explosion_weight_examples():
    assert sim.explosion_weight(0.5, 1.0) == pytest.approx(0.5625, abs=1e-9)
    assert sim.explosion_weight(0.75, 1.0) == pytest.approx(0.19140625, abs=1e-9)
    assert sim.explosion_weight(1.0, 1.0) == 0.0
    assert sim.explosion_weight(2.0, 1.0) == 0.0


def test_module_damage_at_center_is_four_percent():
    # D=24000、无装甲衰减：模块在爆心处收到 960 点待扣伤害
    assert sim.module_damage(24000, 0, 10.07) == pytest.approx(960, rel=0.05)
    # 距离为半径一半时权重 56.25% -> 540
    assert sim.module_damage(24000, 5.035, 10.07) == pytest.approx(540, rel=0.05)


def test_torpedo_armor_decay_is_almost_constant():
    # 100 mm 层约扣 1.0046，500 mm 层约扣 1.0062
    assert sim.torpedo_armor_decay(24000, 100) == pytest.approx(24000 - 1.0046, abs=0.01)
    assert sim.torpedo_armor_decay(24000, 500) == pytest.approx(24000 - 1.0062, abs=0.01)
    assert sim.torpedo_armor_decay(24000, 0) == 24000


def test_overmatch_threshold():
    armor = 100
    threshold = armor ** sim.OVERMATCH_ARMOR_EXP / sim.OVERMATCH_DIVISOR
    assert sim.explosion_overmatch_remaining(threshold - 1, armor) == 0.0
    assert sim.explosion_overmatch_remaining(threshold, armor) == 0.0
    remaining = sim.explosion_overmatch_remaining(threshold * 2, armor)
    assert 0 < remaining < threshold * 2


def test_ap_base_damage_example():
    # 406 mm AP：apDamage=10000、基础系数 0.45、爆炸系数 0.90
    result = sim.ap_base_damage(10000, 0.45, 0.90)
    assert result["base_damage"] == pytest.approx(4500)
    assert result["explosion_base_damage"] == pytest.approx(4050)
    assert result["hull_penetration_term"] == pytest.approx(150)


def test_no_formula_returns_nan_for_valid_inputs():
    for value in (sim.effective_armor_mm(50, 30), sim.ap_penetration_mm(500, 203, 600),
                  sim.torpedo_radius_m(10000)):
        assert math.isfinite(value)
