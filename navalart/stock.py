"""用数据集里的原版零件搭结构：查元数据、取模板、生成并写入 `<part>`。

背景：663 个原版件是**预制件默认网格**，存档里通常只需要
`<part id="…" instanceId="…"><position/><rotation/><scale/><color/><armor/></part>`；
但一部分功能件还需要额外子元素（例如 251 缆绳的 `<rope>`、14/81/427/428 的
`<engine>`、炮塔的 `<turret>`、250 的 `<customPart>`、1629 的 `<counterweight>`）。
这些额外字段没有统一的通用规则，最稳妥的做法是从现成存档里取同型号样件当模板。

用法::

    from navalart import stock
    part = stock.make(306, 10001, position=(0, 2, 5), color="687C88")   # 简单装饰件
    rope = stock.make(251, 10002, template="已有的存档.na")              # 带 <rope> 的模板
    stock.append("base.na", [part, rope], "out.na")
"""
from __future__ import annotations

import copy
import math
import xml.etree.ElementTree as ET
from pathlib import Path

from . import parts as _parts

#: 需要额外子元素的功能件（来自本地存档抽样；不是穷举，优先用样件模板）
KNOWN_EXTRA_CHILDREN = {
    251: ("rope",),
    250: ("customPart",),
    14: ("engine",), 44: ("engine",), 81: ("engine",), 281: ("engine",),
    427: ("engine",), 428: ("engine",), 1601: ("engine",),
    107: ("flag",),
    217: ("aircraft",),
    1629: ("counterweight",),
    122: ("turret",), 121: ("turret",), 618: ("turret",), 255: ("turret",),
    656: ("turret",), 127: ("turret",),
}
#: 由存档参数生成形状、不能用预制件简单放置的编号
PARAMETRIC_IDS = {0, 701, 1669}


def metadata(part_id):
    """返回数据集中该编号的记录；不存在返回 None。"""
    return _parts.get(int(part_id))


def scaled_size(part_id, scale=(1, 1, 1)):
    """按统一缩放（x, y, z）换算数据集里的默认网格尺寸（米）。未知尺寸为 None。"""
    record = metadata(part_id)
    if not record:
        raise ValueError(f"数据集里没有原版零件 {part_id}")
    result = {}
    for axis, index in (("x", 0), ("y", 1), ("z", 2)):
        span = record["size"][axis]["span"]
        result[axis] = None if span is None else span * abs(float(scale[index]))
    return result


def extract_template(source, part_id):
    """从现有存档中取该编号的第一个零件元素（深拷贝），作为放置模板。"""
    root = ET.parse(Path(source)).getroot()
    ship = root.find("ship")
    if ship is None:
        raise ValueError(f"不是有效的 .na（缺 root/ship）: {source}")
    for part in ship.findall("part"):
        if part.get("id") == str(int(part_id)):
            return copy.deepcopy(part)
    raise ValueError(f"{source} 里没有 id={part_id} 的零件可当模板")


def _set_vector(parent, tag, values, axes):
    node = parent.find(tag)
    if node is None:
        node = ET.SubElement(parent, tag)
    for axis, value in zip(axes, values):
        node.set(axis, str(value))
    return node


def make(part_id, instance_id, position=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1),
         color="717C83", gloss=0, armor=None, template=None, extra_children=None):
    """生成一个原版零件的 `<part>` 元素。

    * ``template``：现有存档路径或 ``ET.Element``。用它保留 ``<rope>``、``<engine>``、
      ``<turret>`` 等功能字段，再覆盖位置/旋转/缩放/颜色/装甲。
    * 没有模板时只生成基础字段；功能件（见 ``KNOWN_EXTRA_CHILDREN``）应提供模板。
    * ``0/701/1669`` 不能这样放，请用 ``navalart.loft`` 或 ``navalart.geometry()`` 构造。
    """
    part_id = int(part_id)
    if part_id in PARAMETRIC_IDS:
        raise ValueError(f"{part_id} 号件由存档参数生成形状，请用 loft/native_geometry 构造")
    record = metadata(part_id)
    if record is None and template is None:
        raise ValueError(
            f"数据集里没有原版零件 {part_id}；若存档里有该型号，可用 template 从样件复制"
        )
    required_tags = KNOWN_EXTRA_CHILDREN.get(part_id, ())
    if required_tags and template is None and not extra_children:
        raise ValueError(
            f"{part_id} 号件通常需要额外子元素 {required_tags}；"
            "请用 template（从现有存档取样件）或 extra_children 提供"
        )

    if template is not None:
        if isinstance(template, (str, Path)):
            element = extract_template(template, part_id)
        elif isinstance(template, ET.Element):
            element = copy.deepcopy(template)
        else:
            raise TypeError("template 需为路径或 XML 元素")
        element.set("id", str(part_id))
        element.set("instanceId", str(int(instance_id)))
    else:
        element = ET.Element("part", id=str(part_id), instanceId=str(int(instance_id)))

    _set_vector(element, "position", position, "xyz")
    _set_vector(element, "rotation", rotation, "xyz")
    _set_vector(element, "scale", scale, "xyz")
    color_node = element.find("color")
    if color_node is None:
        color_node = ET.SubElement(element, "color")
    color_node.set("hex", str(color))
    color_node.set("gloss", str(gloss))
    if armor is not None:
        armor_node = element.find("armor")
        if armor_node is None:
            armor_node = ET.SubElement(element, "armor")
        armor_node.set("value", str(armor))

    if extra_children:
        for tag, attributes in extra_children.items():
            child = element.find(tag)
            if child is None:
                child = ET.SubElement(element, tag)
            for key, value in attributes.items():
                child.set(key, str(value))
    return element


def next_instance_id(source) -> int:
    """返回存档内下一个可用的整数 ``instanceId``（当前最大值 + 1）。"""
    root = ET.parse(Path(source)).getroot()
    ship = root.find("ship")
    if ship is None:
        raise ValueError(f"不是有效的 .na（缺 root/ship）: {source}")
    ids = []
    for part in ship.findall("part"):
        raw = part.get("instanceId")
        if raw is not None:
            try:
                ids.append(int(raw))
            except ValueError:
                pass
    return (max(ids) if ids else 0) + 1


def make_cable_251(instance_id, start, end, diameter=0.04, sides=12,
                   color="2B2E33", gloss=0, armor=None, template=None):
    """按世界坐标两端点构造原版 251 缆绳件（含 ``<rope>``）。

    采用雷暴 V47 验证约定：中点定位、按端点差算 Unity ZXY 俯仰/偏航、单位缩放、
    默认 12 边。传入 ``template`` 可保留现有存档 251 样件的附加属性。
    """
    p0 = [float(v) for v in start]
    p1 = [float(v) for v in end]
    if len(p0) != 3 or len(p1) != 3 or not all(math.isfinite(v) for v in (*p0, *p1)):
        raise ValueError("start / end 必须为有限三维坐标")
    dia = float(diameter)
    if not math.isfinite(dia) or dia <= 0:
        raise ValueError("diameter 必须为正数")
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    length = math.sqrt(dx * dx + dy * dy + dz * dz)
    if length < 1e-6:
        raise ValueError("缆绳两端点重合或过短")
    mid = ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0, (p0[2] + p1[2]) / 2.0)
    pitch = (-math.degrees(math.atan2(dy, math.hypot(dx, dz)))) % 360.0
    yaw = math.degrees(math.atan2(dx, dz)) % 360.0
    rope_attrs = {
        "startX": f"{p0[0]:.5f}".rstrip("0").rstrip(".") or "0",
        "startY": f"{p0[1]:.5f}".rstrip("0").rstrip(".") or "0",
        "startZ": f"{p0[2]:.5f}".rstrip("0").rstrip(".") or "0",
        "endX": f"{p1[0]:.5f}".rstrip("0").rstrip(".") or "0",
        "endY": f"{p1[1]:.5f}".rstrip("0").rstrip(".") or "0",
        "endZ": f"{p1[2]:.5f}".rstrip("0").rstrip(".") or "0",
        "diameter": f"{dia:.5f}".rstrip("0").rstrip(".") or "0",
        "sides": str(int(sides)),
    }
    return make(
        251, instance_id,
        position=tuple(round(v, 5) for v in mid),
        rotation=(round(pitch, 5), round(yaw, 5), 0),
        scale=(1, 1, 1),
        color=color, gloss=gloss, armor=armor,
        template=template, extra_children={"rope": rope_attrs},
    )


def append(save_path, new_parts, out_path, *, group=None, overwrite=False):
    """把若干 `<part>` 元素追加到现有存档，写到新文件；拒绝重复 instanceId。

    * ``group``：可选编组名，追加到已有同名 ``<group>``（不存在则新建）。
    * ``overwrite``：默认 ``False`` 拒绝覆盖已存在输出文件。
    """
    source = Path(save_path)
    target = Path(out_path)
    if source.resolve() == target.resolve():
        raise ValueError("输出路径不能与输入相同；请写到新文件")
    root = ET.parse(source).getroot()
    ship = root.find("ship")
    if ship is None:
        raise ValueError(f"不是有效的 .na（缺 root/ship）: {source}")
    existing = {part.get("instanceId") for part in ship.findall("part")}
    new_ids = [element.get("instanceId") for element in new_parts]
    duplicates = {item for item in new_ids if new_ids.count(item) > 1}
    collisions = existing & set(new_ids)
    if duplicates or collisions:
        raise ValueError(f"instanceId 冲突或重复：{sorted(duplicates | collisions)}")
    ship.extend(new_parts)
    if group and new_ids:
        groups_node = ship.find("partGroups")
        if groups_node is None:
            groups_node = ET.SubElement(ship, "partGroups")
        target_group = None
        for g in groups_node.findall("group"):
            if g.get("name") == group:
                target_group = g
                break
        if target_group is None:
            ET.SubElement(
                groups_node, "group",
                name=str(group), hotkey="0", primary=str(new_ids[0]),
                ids=",".join(str(i) for i in new_ids),
            )
        else:
            prev = [item for item in (target_group.get("ids") or "").split(",") if item]
            target_group.set("ids", ",".join(prev + [str(i) for i in new_ids]))
    mode = "wb" if overwrite else "xb"
    with target.open(mode) as stream:
        ET.ElementTree(root).write(stream, encoding="utf-8", xml_declaration=True)
    return target


def place(base_path, out_path, part_id, instance_id=None, *, group=None, overwrite=False, **kwargs):
    """``append`` + ``make`` 一步到位，返回输出路径；省略 ``instance_id`` 时自动分配。"""
    resolved_id = next_instance_id(base_path) if instance_id is None else int(instance_id)
    element = make(part_id, resolved_id, **kwargs)
    return append(base_path, [element], out_path, group=group, overwrite=overwrite)
