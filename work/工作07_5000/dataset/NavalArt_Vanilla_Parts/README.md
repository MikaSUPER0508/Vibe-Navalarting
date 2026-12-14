# NavalArt 原版零件数据集（ID / 名称 / 描述 / 模型 / 图标）

从本机 Steam 原版 NavalArt 中提取，**不依赖游戏本体即可识别零件**。
生成目标：让其他 Agent 能按 ID、中英文名、描述、类别、图标和模型结构定位零件，并能读写船存档中的 `<part id="...">`。

- 游戏：NavalArt（Steam AppID 842780，BuildID 26890371，Unity 2021.3.34f1）
- 安装目录：`D:\STEAM\steamapps\common\NavalArt`
- 零件 ID 槽位：**1670**（0–1669，其中 1668 个有本地化名称；517、630 为占位）
- 有模型：1653；有可导出几何：1649；有官方图标：1657

## 1. 文件清单

| 文件 | 内容 | 用途 |
|---|---|---|
| `data/navalart_parts.json` | 全量数据（含模型层级、网格、材质、统计、组件） | 主数据源，Agent 首选 |
| `data/navalart_parts.jsonl` | 同上，一行一个零件 | 流式/大模型逐条读取 |
| `data/navalart_parts.csv` | 扁平表（ID、名称、类别、价格、网格数、图标、描述） | Excel/表格/快速筛选 |
| `data/summary.json` | 分类计数、缺失 ID 清单 | 校验与概览 |
| `icons/0000.png` … `icons/1669.png` | 游戏自带 256×256 零件预览图 | 视觉识别（最可靠） |
| `textassets/*.txt` | 从游戏内导出的原始数据表 | 追溯价格/火炮/飞机/鱼雷数值 |
| `monoscripts.json` | Unity MonoScript 路径 ID → C# 类名 | 解释 `components` 字段 |
| `build_catalog.py` | 可复现的生成脚本 | 游戏更新后重建 |

> JSON 中的图标路径是相对本目录的 `icons/xxxx.png`；模型路径是 Unity 资源内的引用（见第 3 节）。

## 2. 单条记录结构

```jsonc
{
  "id": 59,
  "id_string": "n59",          // 本地化键：parts.csv 用 n59，descriptions.csv 用 d59
  "save_id": 59,               // 存档/预制体里实际使用的数字 ID
  "name_zh": "日本 460mm/45 94式 三联装炮塔",
  "name_en": "Japanese 460mm/45 Type 94 Three-gun Turret",
  "description_zh": "...",
  "description_en": "...",
  "category": "weapon",        // aircraft / weapon / base / module / engine / decoration
  "subcategory": "naval_gun",  // aa_gun, torpedo_launcher, missile_launcher, radar, rudder ...
  "tags": ["weapon_turrent", "naval_gun"],
  "nation": "Japan",
  "components": ["PartAttribute", "Weapon_Turrent"],  // 游戏内真实组件类名
  "stats": { "price": 4205, "year": 1940, "weight_t": 2700, "turret": { ... } },
  "model": {
    "root_name": "59",
    "root_path_id": 17610,
    "asset_file": "NavalArt_Data/resources.assets",
    "asset_ref": "resources.assets::GameObject[path_id=17610]",
    "mesh_count": 7,
    "vertices": 13088,
    "triangles": 10965,
    "materials": ["Cube1998", "Cube_Metallic_Golden", "..."],
    "bounds": { "min": [...], "max": [...], "center": [...], "size": [11.76, 7.17, 18.93] },
    "meshes": [ { "path_id": 123, "name": "Turret", "vertices": 8887, "triangles": 4971, ... } ],
    "hierarchy": [ { "name": "59", "children": [ { "name": "Pedestal" }, ... ] } ],
    "component_classes": ["PartAttribute", "Weapon_Turrent"],
    "component_scripts": [726, 1230]
  },
  "icon": { "file": "icons/0059.png", "width": 256, "height": 256, "texture_path_id": 4226 },
  "flags": { "has_localization": true, "has_description": true, "has_model": true,
             "has_geometry": true, "has_icon": true }
}
```

`category` / `subcategory` 是**推断值**；`components` 是从游戏资产里读出的真实组件类名，优先级更高。
例如 `Weapon_Turrent` = 舰炮炮塔，`Weapon_AntiAirGun` = 防空炮，`Aircraft_Rts` = 飞机，
`Part_RangeFinder` = 测距仪/火控，`Part_Rotate` = 旋转雷达，`Part_Engine` = 烟囱/引擎。

## 3. 这些信息在游戏里的存放位置（重点）

游戏根目录：`D:\STEAM\steamapps\common\NavalArt\`

| 数据 | 游戏内位置 | 说明 |
|---|---|---|
| **零件模型 / 预制体** | `NavalArt_Data\resources.assets`（索引与结构）<br>`NavalArt_Data\resources.assets.resS`（网格/纹理大块数据） | 模型不是独立 `.obj` 文件，而是 Unity 序列化资源。**零件预制体 = 名字为纯数字 ID 的 GameObject**，并且挂有 `PartAttribute`（MonoScript path id = 726）。模型层级就在这个 GameObject 下面。 |
| **零件图标** | `resources.assets` 内的 `Texture2D` | 纹理名就是数字 ID（如 `59`），256×256，已导出为 `icons/0059.png`。 |
| **零件名称** | `NavalArt_Data\Localization\parts.csv` | 三列：`id,中文名称,英文名称`；键为 `n<ID>`。 |
| **零件描述** | `NavalArt_Data\Localization\descriptions.csv` | 无表头，列为 `d<ID>,中文描述,英文描述,...`。 |
| **价格** | `resources.assets` 内 TextAsset `StaticPartPrice` | `Id,Price,Name`，已导出到 `textassets/StaticPartPrice.txt`。 |
| **年份/重量/HP** | TextAsset `GenericData` | `Id,Year,Weight,OverrideHP,Name`。 |
| **舰炮数据** | TextAsset `TurretData` | 口径、回转、俯仰、伤害、装填、射程、散布等。 |
| **防空炮数据** | TextAsset `AAGunData` | 仰角、射程、CIWS、RPM、DPS 等。 |
| **飞机数据** | TextAsset `AircraftData` | 机型、速度、HP、挂载、鱼雷/炸弹参数等。 |
| **鱼雷数据** | TextAsset `TorpedoData` | 口径、射程、速度、装填、伤害。 |
| **C# 类名表** | `NavalArt_Data\globalgamemanagers.assets` | `MonoScript` 资源；用于把组件 path id 翻译成 `Weapon_Turrent` 等类名。 |
| **存档中的零件引用** | `E:\ShipSaves\*.na`（及 `E:\NavalArt\ShipSaves\*.na`） | XML，`<part id="59">` 的 `id` 就是本数据集的 `save_id`。 |

### 为什么模型要这样找

`resources.assets` 是一个 Unity 序列化文件，里面同时有 UI、场景、测试对象等 23 万个对象。
判断“哪个 GameObject 是某个零件的模型”的依据是：

1. GameObject 的 `m_Name` 等于纯数字（如 `59`）；
2. 它是根对象（`Transform.m_Father == 0`）；
3. 它自己挂有 `PartAttribute` 组件（MonoScript path id `726`）。

满足这三条的每个 ID 恰好有一个根对象（1653 个 ID）。它的子层级 + MeshFilter/MeshRenderer 就是模型。
`resources.assets.resS` 里是对应的顶点/索引/纹理数据。

## 4. 快速识别示例

```python
import json
parts = json.load(open("data/navalart_parts.json", encoding="utf-8"))["parts"]
by_id = {p["id"]: p for p in parts}

p = by_id[59]
print(p["name_en"], p["components"], p["icon"]["file"])

# 按英文名/中文名/描述模糊搜索
q = "460mm"
hits = [p for p in parts if q.lower() in (p["name_en"] + p["name_zh"] + p["description_en"]).lower()]
print([(p["id"], p["name_en"]) for p in hits[:10]])
```

- 只看武器：`category == "weapon"`；只看飞机：`category == "aircraft"`。
- 只看有模型的：`flags.has_model`；只看有官方图的：`flags.has_icon`。
- 用图识别最稳：直接查看 `icons/{id:04d}.png`。
- 要看模型结构：读 `model.hierarchy` / `model.meshes` / `model.bounds`。

## 5. 在存档里操作零件

`.na` 存档是 XML，零件条目形如：

```xml
<part id="59">
  <position x="0" y="0" z="0" />
  <rotation x="0" y="0" z="0" />
  <scale x="1" y="1" z="1" />
  <color hex="323437" />
  <armor value="12" />
</part>
```

- `id`：本数据集的 `save_id`（纯数字，**不要写 `n59`**）。
- 可变形船体/结构件还会带 `<data length=... height=... frontWidth=... backWidth=... .../>`。
- 旋转是欧拉角，缩放可为负（镜像）。
- `armor` 为装甲值，`color` 为十六进制 RGB(A)。
- 自定义零件（`CustomPart`）引用的是工坊/本地自定义件，不在本数据集范围内。

## 6. 覆盖与已知缺口

| 情况 | 数量 | ID |
|---|---|---|
| 有模型根对象 | 1653 | — |
| 无模型根对象 | 17 | 146, 181, 198, 199, 200, 517, 630, 1453, 1465, 1487, 1488, 1489, 1490, 1491, 1492, 1496, 1633 |
| 有模型但无序列化网格（运行时生成） | 4 | 0（可调节船体）, 251, 701, 1669（自由船体） |
| 无官方图标 | 13 | 96, 181, 630, 1453, 1465, 1487–1492, 1496, 1633 |
| 无本地化名称/描述 | 2 | 517, 630 |

说明：

- 这 17 个 ID 在游戏资源里没有 `PartAttribute` 根对象，属于未使用/隐藏/被移除的条目；其中 96、517 仍有图标。
- 0/251/701/1669 是程序化几何（船体），游戏运行时生成网格，所以 `has_geometry=false`，但图标与模型根对象存在。
- 模型层级里可能包含游戏预制体中“激活的展示用子物体”（例如某些发射装置下会带基座/装饰），
  因此 `bounds`/`mesh_count` 用于近似识别，不作为严格碰撞尺寸。**视觉识别请优先用官方图标**。
- `category` 对 649 个只有 `PartAttribute` 的零件是按名称/描述推断的；`components` 是精确的。

## 7. 重建方法

依赖：Python 3、`UnityPy`、`numpy`、`Pillow`。

```powershell
python build_catalog.py
```

脚本会读取上面的游戏路径，重新导出 `data/` 与 `icons/`。如果游戏更新导致 ID 或资源布局变化，优先检查：

1. `resources.assets` 里数字 GameObject 是否仍挂 `PartAttribute`（脚本 726 是否变化）；
2. `Localization/parts.csv`、`descriptions.csv` 的键格式；
3. 图标纹理名是否仍为数字 ID。

## 8. 数据来源与限制

- 仅包含**原版（vanilla）**零件，不包含 Steam 创意工坊/本地 MOD 的自定义零件。
- 名称/描述/图标/模型均直接来自本机游戏文件；没有网络抓取。
- 游戏版本升级后 ID 可能增删，使用前看 `data/summary.json` 的 `missing_*` 清单。
- 本数据集用于识别、检索、存档编辑和二次开发；模型版权归 NavalArt 原作者所有。
