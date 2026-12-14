"""NavalArt 伤害与装甲的离线复算（公式来源：`Navalart_Project_Notes.md`）。

这些是**离线复算**，不是游戏内实测；所有报告必须带 ``game_runtime_test: false``。
公式逐条对应该文件已核对的版本（Steam Build 26864533 / 26890371 / 27281328），
若游戏更新后数值变动，需要重新核对再更新这里。

对应关系：
* 等效装甲与穿深：`## NavalArt · 炮弹伤害、AP 衰减与装甲`
* 鱼雷爆炸：`## NavalArt · 鱼雷命中、爆炸与防雷`
"""
from __future__ import annotations

import math

ARMOR_COS_FLOOR = 0.33
AP_PENETRATION_COEFF = 0.560756
AP_PENETRATION_MASS_EXP = 0.5506
AP_PENETRATION_CALIBER_EXP = -0.6521
AP_PENETRATION_SPEED_EXP = 1.1001
AP_FUSE_DELAY_S = 0.035
AP_FUSE_THRESHOLD_RATIO = 0.20
TORPEDO_RADIUS_COEFF = 6.5
MODULE_DAMAGE_FACTOR = 0.04
EXPLOSION_OVERMATCH_EXP = 0.8
OVERMATCH_DIVISOR = 11481.93
OVERMATCH_ARMOR_EXP = 3.9218


def effective_armor_mm(thickness_mm: float, angle_from_normal_deg: float) -> float:
    """等效装甲：``A / max(0.33, cosθ)``，θ 自法线计，上限约 3.03 倍标称值。"""
    cos_theta = abs(math.cos(math.radians(angle_from_normal_deg)))
    return thickness_mm / max(ARMOR_COS_FLOOR, cos_theta)


def ap_penetration_mm(mass_kg: float, caliber_mm: float, speed_mps: float, turret_factor: float = 1.0) -> float:
    """普通炮弹的初始穿深（毫米）。

    有穿深覆盖值时游戏直接读取覆盖值，本函数只覆盖「无覆盖值」路径。
    """
    return (
        AP_PENETRATION_COEFF
        * mass_kg ** AP_PENETRATION_MASS_EXP
        * caliber_mm ** AP_PENETRATION_CALIBER_EXP
        * speed_mps ** AP_PENETRATION_SPEED_EXP
        * turret_factor
    )


def ap_after_armor(penetration_mm: float, armor_effective_mm: float) -> dict:
    """弹速衰减后穿越一层装甲：返回剩余弹速比例与下一层可用穿深。

    条件 ``A_eff < P`` 才穿透；穿出弹速 ``v × sqrt(1 − (A_eff/P)^1.1)``，
    下一层穿深按 ``v^1.1001`` 等比缩放。
    """
    if armor_effective_mm >= penetration_mm:
        return {
            "penetrates": False,
            "velocity_ratio": None,
            "penetration_after_mm": None,
        }
    ratio = 1.0 - (armor_effective_mm / penetration_mm) ** 1.1
    velocity_ratio = math.sqrt(ratio)
    penetration_after = penetration_mm * velocity_ratio ** AP_PENETRATION_SPEED_EXP
    return {
        "penetrates": True,
        "velocity_ratio": velocity_ratio,
        "penetration_after_mm": penetration_after,
    }


def ap_fuse(caliber_mm: float, armor_effective_mm: float) -> dict:
    """引信触发判定：单层等效厚度严格大于口径 20% 才启动 0.035 秒延迟。"""
    triggers = armor_effective_mm > AP_FUSE_THRESHOLD_RATIO * caliber_mm
    return {"triggers": triggers, "delay_s": AP_FUSE_DELAY_S if triggers else None}


def torpedo_radius_m(explosion_damage: float) -> float:
    """鱼雷实际爆炸半径：``R = 6.5 × sqrt(D / 10000)``。

    舰射鱼雷的 ``D = 2.4 × Weapon_Torpedo.damage``，空投为 ``D = AirWeapon_Torpedo.damage``。
    """
    return TORPEDO_RADIUS_COEFF * math.sqrt(explosion_damage / 10000.0)


def explosion_weight(distance: float, radius: float) -> float:
    """爆炸距离权重：``w = (1 − r²/R²)²``；超出半径为 0。"""
    if radius <= 0 or distance >= radius:
        return 0.0
    return (1.0 - (distance / radius) ** 2) ** 2


def torpedo_armor_decay(damage: float, armor_mm: float) -> float:
    """鱼雷爆炸穿过多层装甲的衰减：``max(0, D_in − A^0.001)``。

    两类鱼雷的爆炸装甲参数均为 M1=1、M2=0.001、P=1；0 mm 层直接跳过。
    """
    if armor_mm <= 0:
        return damage
    return max(0.0, damage - armor_mm ** 0.001)


def explosion_overmatch_remaining(damage: float, armor_mm: float) -> float:
    """爆炸穿过遮挡层的 Overmatch 衰减。

    阈值 ``T = A^3.9218 / 11481.93``；传入份额 ``D_in ≤ T`` 归零，
    否则剩余 ``D_in × [1 − (T/D_in)^0.8]``。
    """
    if armor_mm <= 0:
        return damage
    threshold = armor_mm ** OVERMATCH_ARMOR_EXP / OVERMATCH_DIVISOR
    if damage <= threshold:
        return 0.0
    return damage * (1.0 - (threshold / damage) ** EXPLOSION_OVERMATCH_EXP)


def ap_base_damage(turret_ap_damage: float, damage_modifier: float,
                   explosion_modifier: float) -> dict:
    """按口径修正曲线换算基础伤害：``D = apDamage × modifier``，起爆基准为 ``D × explosion_modifier``。"""
    hull_damage = turret_ap_damage * damage_modifier
    return {
        "base_damage": hull_damage,
        "explosion_base_damage": hull_damage * explosion_modifier,
        "hull_penetration_term": hull_damage / 30.0,
    }


def module_damage(damage: float, distance: float, radius: float) -> float:
    """模块在爆炸中收到的待扣伤害：``D_i × w × 0.04``（``D_i`` 为装甲衰减后的份额）。"""
    return damage * explosion_weight(distance, radius) * MODULE_DAMAGE_FACTOR
