# 游戏核心文件与离线渲染 / 模拟边界

本仓库的离线能力（构件索引、装甲/炮弹/鱼雷公式）都源自**本机合法安装的 NavalArt**。
本文说明这些数据来自哪里、哪些能离线做、哪些必须以游戏内实测为准。

## 定位安装

`navalart game info`（实现见 `navalart/game.py`）按以下顺序查找：

1. `--install PATH` 显式指定；显式指定后**只认它**，不回退（避免路径写错被掩盖）。
2. 环境变量 `NAVALART_INSTALL`。
3. 注册表 `HKCU\Software\Valve\Steam\SteamPath` → 解析 `steamapps/libraryfolders.vdf`
   的全部库路径，并加上常见 Steam 目录，逐个尝试 `<库>/steamapps/common/NavalArt`。

输出字段：`passed`、`install`、`build_id`、`files[{key,path,present,size[,sha256]}]`、
`missing`、`game_runtime_test`。加 `--hash` 才会计算 SHA-256（`resources.assets` 约 455 MB，较慢）。

## 版本核对

- `build_id` 来自安装上级目录的 `appmanifest_842780.acf` 的**第一条** `buildid`
  （其后嵌套的 depot 记录各有自己的 buildid，不要取错）。
- 官方历史记录里核对过的版本号包括：`26864533`（炮弹/装甲）、`26890371`（鱼雷）、
  `27281328`（插件工作记录）。改动结论前先确认当前 build 是否与记录一致。
- `app.info` 应为 `RZEntertainment` / `NavalArt`，可用来排除认错游戏。

## 核心文件各管什么

| 文件 | 相对安装根 | 作用 |
|---|---|---|
| `Assembly-CSharp.dll` | `NavalArt_Data/Managed/` | 玩法逻辑：`WeaponConfig`、`Ship_Manager.Damage`、`Weapon_Bullet`、`ArmorVsProjectileSolver`、`PartClass` 等 |
| `resources.assets` | `NavalArt_Data/` | `parts/` 预制件（含几何与碰撞盒）、`Localization/parts.csv`、`Configs/WeaponConfig` |
| `app.info` | `NavalArt_Data/` | 厂商与产品名 |

仓库里的 `Navalart_Stock_Construction_Parts.csv`（664 个原版件 + 3 个隐藏兼容件）就是
从 `resources.assets` 的 `parts/` 导出、用 `Localization/parts.csv` 对上中英文名，
再按 `Assembly-CSharp.dll` 的 `PartClass` / 脚本继承关系筛过的结果。

## 离线能做什么

| 能力 | 入口 | 依赖 |
|---|---|---|
| 存档结构审计 | `navalart audit` / `summary` | 纯标准库 |
| 底稿/候选比对 | `navalart compare` | 纯标准库 |
| 世界坐标与实际网格 | `navalart.geometry().mesh(part)` | numpy |
| 构件元数据检索 | `navalart parts` | 标准库 + CSV |
| 装甲/炮弹/鱼雷公式复算 | `Navalart_Project_Notes.md` 记录的公式 | numpy（数值复算） |
| 离线预览渲染 | `navalart render FILE --out DIR`（内部调 `scripts/render_na.py`） | **Blender**（人类监督操作时的刚需） |
| 装甲/炮弹/鱼雷公式 | `navalart sim ap …`、`navalart sim torpedo …` | numpy（数值复算） |

**Blender 说明**：由人类监督操作或交付时，渲染与预览验收必须用 Blender；它通过
`--blender`、环境变量 `NAVALART_BLENDER`、PATH 或 Steam 库的 `common/Blender` 定位。
本机实测 Blender 4.1.1 对 `samples/minimal.na` 可正常输出 perspective / side / top 三张预览图。
无头 Agent 与 CI 未安装 Blender 时只跳过渲染项，其余离线验证不受影响。

## 离线做不到什么（必须实测）

- 游戏加载、碰撞与物理表现、浮力体积、水线读数。
- 材质在游戏内的实际观感、磨损与闪烁。
- 模组/插件在运行时的效果（如插件机构绑定、有效马力属性生效）。
- 舰装功能件（炮塔、烟囱动力、螺旋桨、舵等）的运行时行为。

**所有离线报告都带 `game_runtime_test: false`。** 交付时应明确区分「离线复算通过」
与「游戏内实测通过」，不得用前者替代后者。

## 安全边界

- `Assembly-CSharp.dll`、`resources.assets` 属游戏本体资源，**不进入本仓库**；
  只由使用者在本地读取，按 `LICENSE` 不得再分发。
- 解析游戏文件前先记录 build_id 与文件 SHA-256，便于结论复现与版本对照。
