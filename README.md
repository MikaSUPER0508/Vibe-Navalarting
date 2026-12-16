# Vibe-Navalarting

![CI](https://github.com/MikaSUPER0508/Vibe-Navalarting/actions/workflows/ci.yml/badge.svg)

AI 这东西其实挺好的，大幅度地缩小了人和人之间的差距。很多信息差，很多能力上的差距，都能用 AI 来抹平
至于有些人不愿意接受 AI，那就是人的问题了

NavalArt 原生船体、上层结构与组合件的**制作方法库 + 离线验证工具链**。

本仓库把长期积累的建模经验、验收规则和 Python 分析脚本集中版本化，让每一次返工都有据可查、可以复现。

---

## 这是什么

NavalArt 的 `.na` 存档本质是 XML：`root/ship/part` 下的每个零件通过 `position` / `rotation` / `scale` 变换到世界坐标。零件类型有三类主力构造件：

| 编号 | 用途 | 关键约束 |
|---|---|---|
| **0** 可调船体 | 直圆杆、椭圆梁、锥台、规则梯形板、环形围板规则段 | 前后沿局部 Z；曲率 0 为方截面、1 为圆/椭圆截面 |
| **701** 顶点编辑船体 | 不规则八顶点实体、斜外板、扭曲过渡、非规则孔边 | **ABCD 面必须朝前**；吸附容差统一 `0.001 m` |
| **1669** 自由船体 | 沿一个方向连续变截面的封闭体（主船体、上层、整流罩） | 关键处加截面，连续区少布点 |

进仓内容以「怎么造、怎么验」为主，成品存档本身不在此默认跟踪（见下方《仓库边界》）。

## 造船主线（本仓库的主用途）

> 项目使命与取舍原则见 **[docs/mission.md](docs/mission.md)**：
> 最大化 AI Agent 的 NavalArt 造船能力，多快好省地完成船只存档的还原与构造。

**以造船为主，其他功能为辅。** 造船 = 按参考（OBJ / 现有存档）制作或返工 NavalArt
原生船体、上层结构与组合件。主线五步：**读底稿 → 选件与构造 → 离线验收 → 渲染复核 → 安全发布**，
详见 **[docs/shipbuilding-workflow.md](docs/shipbuilding-workflow.md)**。

```powershell
python examples/build_demo_ship.py demo.na    # 最小造船示例：2×701 + 1×0 号烟囱
navalart audit demo.na                        # 结构审计
navalart render demo.na --out previews        # Blender 渲染（人类监督时刚需）
```

构件查询（`navalart parts`）、游戏核心定位（`navalart game info`）、伤害公式复算
（`navalart sim`）都是辅助功能，服务于造船与验收。

## 给其他 Agent 的接入方式

本仓库刻意做成「纯文本 + 可自验证」的环境，其他 Agent 克隆后不需要游戏、不需要真实存档即可开工：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
navalart doctor      # 环境自检，全 ok 才继续
pytest               # 离线用例全绿
```

接入顺序与判据写在 **[AGENTS.md](AGENTS.md)**（工作契约、仓库地图、验证契约），
机器可读索引在 **[llms.txt](llms.txt)**，目录主次见 **[docs/repo-index.md](docs/repo-index.md)**
（活跃区 vs 历史归档）。核心命令：

```powershell
navalart audit samples/minimal.na          # 审计
navalart compare base.na cand.na           # 比对
navalart summary samples/seam701.na        # 陌生存档定向
navalart parts --search 船体               # 查原版构件索引
navalart parts --purpose 栏杆              # 按用途筛原版零件
navalart place base.na out.na --id 800 --instance-id 90001 --position 0 1 2   # 放置原版零件
navalart game info                         # 定位本机游戏（可选）
navalart sim ap --penetration 400 --thickness 100 --angle 60   # 装甲/穿深复算
navalart loft hull.obj hull.na --stations 12                   # OBJ 切站放样
navalart history --ship schlieffen                             # 迭代版本链
navalart batch verify work/ --workers 4                        # 批量验收
navalart acceptance hull.na                                    # 验收记录（离线+游戏内待测清单）
navalart version-diff schlieffen --markdown diff.md            # 相邻版本差异摘要
navalart sample --out scratch.na           # 取一份样例试验
```

所有输出为 JSON，**只有 `passed` 是判据**；报告恒带 `game_runtime_test: false`，表示离线验证不等同游戏内实测。

## 仓库结构

```
.
├── AGENTS.md                      # 项目硬性约定（701 朝向、吸附容差、涂装物理、缆线件）
├── GEMINI.md                      # Gemini / Antigravity 入口（指针）
├── llms.txt                       # 面向 LLM/Agent 的仓库索引
├── navalart/                      # 工具封装：稳定 API + navalart 命令行
├── docs/                          # na-format.md（格式契约）、game-core.md（游戏文件边界）
│                                  # repo-index.md（活跃区 vs 历史归档）
│                                  # shipbuilding-workflow.md（造船主线，先读）
│                                  # mission.md（项目使命与重心）
│                                  # iteration-guide.md（迭代接续流程）
├── tools/sync_kit_docs.py         # 根目录文档 → 技能包快照同步与漂移检查
├── samples/                       # minimal.na（0 号）、seam701.na（701 双件）样例
│                                  # freeform1669.na（1669 样例）
├── examples/build_demo_ship.py    # 最小造船示例（可运行）
├── tests/                         # Agent 接入层契约测试
├── Navalart_Building_Handbook.md  # 建模手册：船体 / 甲板 / 舰桥 / 围板 / 轴舵 / 减件 / 验收
├── Navalart_Project_Notes.md      # 项目经验：装甲、炮弹、鱼雷、物理精简、参考船实例
├── Navalart_Livery_Study.md       # 涂装研究
├── Navalart_Stock_Construction_Parts.csv   # 667 条构件索引（664 原版 + 3 隐藏兼容件）
├── NavalArt_Agent_Kit/            # 可移植的 Agent 技能包（含全部脚本与参考资料）
│   └── navalart-native-shipwright/
│       ├── SKILL.md
│       ├── references/            # 建模、格式、弹药、历史案例等分主题资料
│       └── scripts/               # audit_na / native_geometry / publish_na / render_na + 测试
├── work/                          # 逐版本施工目录（每个 case 一套脚本与记录）
├── outputs/                       # 阶段性交付（存档与预览图本地留存，不进 git）
└── schlieffen_v53/                # 当前迭代工作区
```

## 快速开始

```powershell
# 1. 创建隔离环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安装依赖与 navalart 命令
pip install -e ".[dev]"

# 3. 自检 + 跑测试（离线用例，不碰真实存档）
navalart doctor
pytest
```

> **Blender 是必需项**：由人类监督操作或交付时，离线渲染与预览验收（`navalart render`）
> 必须用 Blender。仅无头 Agent / CI 可在没有 Blender 的环境里跳过渲染项。

测试覆盖：存档结构审计（件数、编组、未知模组件）、几何复算与体积、组合件边界、
`verify` 各类检查（701 朝向/上下顺序/世界倒置/接缝/涂装物理/缆线/锚链）、OBJ 放样与分层、
验收记录与版本差异、迭代版本链与批量流水线，以及本机 Blender 渲染与伤害公式复算。

## 常用脚本

| 脚本 | 作用 |
|---|---|
| `scripts/audit_na.py` | 审计 `.na`：零件计数、编组一致性、未知件保留 |
| `scripts/native_geometry.py` | 把零件变换到世界坐标并回读实际网格 |
| `scripts/publish_na.py` | 原子化发布：备份、防覆盖、防陈旧写入 |
| `scripts/render_na.py` | 离线渲染预览 |
| `scripts/inspect_custom_part.py` | 检查自定义/模组件 |

## 仓库边界

**跟踪**：`.md` 文档、`.py` 脚本、`.csv` 索引、`.ps1`/`.yml`/`.toml` 配置。

**不跟踪**（`.gitignore` 为白名单策略，默认全部忽略后反向放行）：

| 内容 | 体积量级 | 去向 |
|---|---:|---|
| `.na` / `.napart` 成品存档 | 1.70 GB | 作者挑选后走 Releases 或 Git LFS |
| 预览图 `.png` | 1.21 GB | 本地留存，交付时随 Release 附带 |
| 交付 `.zip` | 1.06 GB | GitHub Releases 附件 |
| 过程产物 `.npz` / `.npy` / `.obj` / 网格转储 | 1.6 GB | 可本地重算，不入库 |
| 打包的第三方依赖（`deps/` `_deps/` `.venv/`） | 1.27 GB | 用 `requirements.txt` 重建 |

单个文件若要破例入库，用 `git add -f <文件>`。

## 开发约定

- `.na` 是 XML，提交前先跑 `audit_na`，确认件数与编组，再比对 `instanceId` 差异。
- 701 件的朝向与 1 毫米吸附是所有交付的硬门槛，验收以**最终文件回读**为准，不以建模时的中间结果为准。
- 每个 `work/<case>` 保留输入副本、构造脚本、候选与检查结果，便于复现。
- 离线验证与游戏内验证要分开陈述；未做实测的部分必须写明。

## 许可

本项目包含来自 NavalArt 游戏的研究笔记与衍生数据，**仅用于个人研究与建模参考**，
不构成对游戏素材的再授权；游戏本体资源不得再分发。详见 [LICENSE](LICENSE)。
