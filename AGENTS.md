# NavalArt 船体制作 · Agent 工作契约

本仓库是给 **其他 Agent（GPT / Codex / Claude 等）直接接手**的代码库环境：
纯文本入库、二进制不入库、离线可自验证。新接手的 Agent 请按下面顺序读。

---

## 1. 开工前三步

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .            # 安装 navalart 包与 navalart 命令
navalart doctor             # 自检：全部 ok 才开工
pytest                      # 28 个离线用例，应当全绿
```

`navalart doctor` 会检查 Python ≥ 3.11、上游脚本可定位、`audit_na`/`publish_na`/`native_geometry`
可导入、numpy 可用，并用自带样例存档跑一次真实审计。**任何一项失败就先修环境，不要开始建模。**

## 2. 工具入口

| 命令 | 作用 |
|---|---|
| `navalart audit FILE` | 审计单个 `.na`：件数、编组一致性、未知模组件保留情况 |
| `navalart compare BASE CAND` | 底稿与候选逐字段比对，`--max-parts/--max-added` 可设件数上限 |
| `navalart publish --candidate … --target … --expected-sha256 … --backup-dir …` | 备份 + 原子替换现场存档；**必须先记录原始哈希** |
| `navalart sample --out X.na` | 复制自带样例存档做试验 |
| `navalart doctor` | 环境自检 |
| `navalart skill` | 打印技能说明（`SKILL.md`）位置 |
| `python -m navalart …` | 与上面完全等价，未装控制台脚本时用这个 |

Python 调用面（不需要拼 `sys.path`）：

```python
import navalart
navalart.inspect("samples/minimal.na")          # -> dict
navalart.compare("base.na", "cand.na")          # -> dict
navalart.kit.scripts_dir()                      # 上游脚本目录
navalart.geometry()                             # native_geometry 模块
```

**判据只有 JSON 里的 `passed`。** 所有报告都带 `game_runtime_test: false`——
离线结论不等于游戏内实测，交付时必须分开陈述。

## 3. 仓库地图

| 位置 | 内容 | 什么时候读 |
|---|---|---|
| `README.md` | 项目总览、仓库边界 | 第一次接手 |
| `AGENTS.md` | 本文件：契约与铁律 | 开工前 |
| `Navalart_Building_Handbook.md` | 建模手册：船体/甲板/舰桥/围板/轴舵/减件/验收 | 动手前 |
| `Navalart_Project_Notes.md` | 经验库：装甲、炮弹、鱼雷、物理精简、参考船实例 | 查具体数值与案例 |
| `Navalart_Livery_Study.md` | 涂装研究 | 做涂装时 |
| `Navalart_Stock_Construction_Parts.csv` | 664 个原版建造件索引（编号/中英文名/尺寸/碰撞盒） | 选零件时 |
| `NavalArt_Agent_Kit/navalart-native-shipwright/` | 可移植技能包：`SKILL.md` + `references/` + `scripts/` | 需要分主题资料时 |
| `navalart/` | 本仓库的工具封装（CLI + 稳定 API） | 调工具时 |
| `samples/minimal.na` | 最小可用样例存档 | 做试验时 |
| `tests/` | Agent 接入层契约测试 | 改代码后 |
| `work/<case>/` | 逐版本施工记录：脚本 + 输入副本 + STATE.md | 复现历史返工 |
| `outputs/`、`OUTPUT/` | 阶段性交付（存档/预览图，**不进 git**） | 查历史成品 |

## 4. 工程硬性约定（不可协商）

- 本项目今后交付的 701 号顶点编辑船体全都要求 ABCD 面朝前。船上零件以存档舰艏方向为前，独立组合件以导出时约定的前向为前。适用于生成、返工、镜像、阵列和组装后的结果。
- 从最终 `.na` 或 `.napart` 回读 701 顶点并应用实际变换，逐件确认 ABCD 面朝前，且其平均前向坐标大于对侧 I–IV 面。项目常用舰艏方向为 `+Z`，使用前以当前存档坐标为准。
- 所有 701 号件的吸附容差统一为 `0.001` 米（1 毫米）。用实际世界坐标计算对应顶点的三维距离，距离超过阈值时按接缝另行修整。
- 专用于涂装的附加方块和薄片统一关闭物理计算，最终存档逐件回读确认 `ignorePhysics="true"`。直接改色的承重外板、甲板和上层结构沿用自身物理属性。优先复用原件和共用色界，尽量减少涂装净增件数。
- 后续新建或返工的缆线统一用原版 251 号缆绳件。按实际世界坐标设置两端与直径，并从成品回读端点。锚链仍使用原版链节件。
- 建模、减件与验收案例见 [Navalart_Building_Handbook.md](Navalart_Building_Handbook.md)，其他项目约定见 [Navalart_Project_Notes.md](Navalart_Project_Notes.md)。

## 5. 验证契约

1. **改存档前后都要跑 `navalart audit`**，确认件数与编组没有意外变化。
2. **比对底稿与候选用 `navalart compare`**，件数上限用 `--max-parts`，新增件用 `--max-added`。
3. **写回现场存档只走 `navalart publish`**：它要求提供开工时记录的 `--expected-sha256`，
   若目标已被改动会直接拒绝，不允许刷新哈希绕过。
4. **验收以最终文件回读为准**，不以建模过程中的中间结果为准。
5. 未做的事要写明：游戏内加载、碰撞、浮力、水线等实测不在本仓库的离线验证范围内。

## 6. 提交约定

- 只有 `.md` / `.py` / `.csv` / `.ps1` / `.toml` / `.yml` 类文本资产入库。
- `.na`、`.png`、`.zip`、`.npz`、`deps/`、`.venv/` 一律不入库；例外见 `.gitignore` 末尾。
- 提交前跑 `pytest`；改动涉及存档结构时附上 `navalart audit` 的 JSON 结果。
- 单个大文件确需入库时用 `git add -f`，并在提交信息里说明理由。
