# Vibe-Navalarting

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

## 仓库结构

```
.
├── AGENTS.md                      # 项目硬性约定（701 朝向、吸附容差、涂装物理、缆线件）
├── Navalart_Building_Handbook.md  # 建模手册：船体 / 甲板 / 舰桥 / 围板 / 轴舵 / 减件 / 验收
├── Navalart_Project_Notes.md      # 项目经验：装甲、炮弹、鱼雷、物理精简、参考船实例
├── Navalart_Livery_Study.md       # 涂装研究
├── Navalart_Stock_Construction_Parts.csv   # 664 个原版建造件索引
├── NavalArt_Agent_Kit/            # 可移植的 Agent 技能包（含全部脚本与参考资料）
│   └── navalart-native-shipwright/
│       ├── SKILL.md
│       ├── references/            # 建模、格式、弹药、历史案例等分主题资料
│       └── scripts/               # audit_na / native_geometry / publish_na / render_na + 测试
├── work/                          # 逐版本施工目录（每个 case 一套脚本与记录）
├── outputs/  OUTPUT/              # 阶段性交付（存档与预览图本地留存，不进 git）
└── schlieffen_v53/                # 当前迭代工作区
```

## 快速开始

```powershell
# 1. 创建隔离环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. 安装依赖
pip install -r requirements.txt

# 3. 跑测试（19 个离线用例，全部使用构造 fixture，不碰真实存档）
pytest
```

测试覆盖三类行为：存档结构审计（件数、编组、未知模组件）、几何复算（圆台体积、镜像、高度截断）、组合件边界（不伪造未知几何）。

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

本项目包含来自 NavalArt 游戏的拆包资源与研究笔记，**仅用于个人研究与建模参考**，不构成对游戏素材的再授权。
