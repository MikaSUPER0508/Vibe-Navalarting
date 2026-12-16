# NavalArt 船体制作 · Agent 工作契约

本仓库是给 **其他 Agent（GPT / Codex / Claude 等）直接接手**的代码库环境：
纯文本入库、二进制不入库、离线可自验证。新接手的 Agent 请按下面顺序读。

**以造船为主，其他功能为辅。** 开工前先读
[docs/mission.md](docs/mission.md)（使命与重心）与
[docs/shipbuilding-workflow.md](docs/shipbuilding-workflow.md)（造船主线五步），
再读本文件。

---

## 1. 开工前三步

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"     # 安装 navalart 包、navalart 命令与 pytest
navalart doctor             # 自检：全部 ok 才开工
pytest                      # 离线用例，应当全绿
```

**Blender 是「人类监督操作」时的刚需。** 本项目由人类监督操作或交付时，离线渲染
与预览验收必须使用 Blender（`navalart render FILE --out DIR`，本机实测 Blender 4.1.1
可正常出图）。仅无头 Agent 与 CI 可在没有 Blender 的环境里跳过渲染项——`doctor` 中
`blender (optional)` 只问「有没有」，不代表可以不做渲染验收。Blender 可用
`--blender` / 环境变量 `NAVALART_BLENDER` 指定，默认会查 PATH 与 Steam 库的
`common/Blender`。

`navalart doctor` 会检查 Python ≥ 3.11、上游脚本可定位、`audit_na`/`publish_na`/`native_geometry`
可导入、numpy 可用，并用自带样例存档跑一次真实审计。**任何一项失败就先修环境，不要开始建模。**

## 2. 工具入口

| 命令 | 作用 |
|---|---|
| `navalart audit FILE` | 审计单个 `.na`：件数、编组一致性、未知模组件保留情况 |
| `navalart compare BASE CAND` | 底稿与候选逐字段比对，`--max-parts/--max-added` 可设件数上限 |
| `navalart publish --candidate … --target … --expected-sha256 … --backup-dir …` | 备份 + 原子替换现场存档；**必须先记录原始哈希** |
| `navalart summary FILE` | 陌生存档快速定向：件数、类型分布、编组、警告（失败也返回 JSON） |
| `navalart verify FILE\|DIR ...` | **一锤定音**：结构 + 701 朝向/体积/上下顺序 + 件数上限；目录可批量 |
| `navalart verify --check-seams --check-livery --check-cables` | 追加：0.001 m 接缝（含 T 型/0 号）、涂装物理、251 缆线校验；`--seam-allow-gap` 设刻意缝隙 |
| `navalart loft OBJ OUT [--mode 701\|1669\|both]` | OBJ 切站放样；`--method feature` 特征线层位（与自适应纵向加密融合）、`--layers N` 分层 |
| `navalart batch verify PATH... [--workers N]` | 并行批量验收多存档，汇总报告 |
| `navalart batch loft SRC OUT [--workers N]` | 并行批量放样多 OBJ |
| `navalart history [--ship NAME]` | 查看同舰迭代版本链（含 STATE.md 标题） |
| `navalart history --check` | 版本链完整性检查（命名错误判失败，重名/缺 STATE.md 记警告） |
| `navalart new-case SHIP VERSION [--from DIR]` | 创建下一版目录 + STATE.md 模板，可复制上一版脚本 |
| `navalart acceptance CANDIDATE [--base BASE]` | 生成验收记录 `acceptance.json/md`；`--game-tested NOTE` 记录人类实测，`--evidence FILE` 附证据 |
| `navalart version-diff SHIP [--from A --to B]` | 相邻版本差异摘要（文件增删改/行变化，`--saves` 比较同名存档） |
| `navalart parts --search 船体` | 查原版构件索引（667 条：664 原版件 + 3 隐藏兼容件） |
| `navalart parts --purpose 栏杆` | 按项目用途筛原版件（如 锚与系泊、栏杆、围板与挡浪结构） |
| `navalart place BASE OUT --id 800 --instance-id N` | 用数据集放一个原版件；功能件加 `--template SAVE` 保留专用字段 |
| `navalart part 1669` | 取单个构件详情；不存在时退出码 3 |
| `navalart game info [--hash]` | 定位本机游戏、读 buildid 与核心文件（未装游戏不报错） |
| `navalart render FILE --out DIR` | 用 Blender 渲染 0/701 几何（**人类监督操作时刚需**） |
| `navalart sim ap --penetration 400 --thickness 100 --angle 60` | 装甲/穿深/引信公式离线复算 |
| `navalart sim torpedo --damage 24000 --distance 5 --armor 100` | 鱼雷爆炸半径/权重/衰减公式复算 |
| `navalart sample --out X.na [--preset minimal\|seam701\|freeform1669]` | 复制自带样例存档做试验 |
| `navalart doctor` | 环境自检 |
| `navalart skill` | 打印技能说明（`SKILL.md`）位置 |
| `python -m navalart …` | 与上面完全等价，未装控制台脚本时用这个 |

退出码约定：`0` 通过 / `1` 审计或比对失败 / `2` 用法错误 / `3` 查询对象不存在。

Python 调用面（不需要拼 `sys.path`）：

```python
import navalart
navalart.inspect("samples/minimal.na")          # -> dict
navalart.summary("samples/seam701.na")          # 失败也返回 dict，不抛异常
navalart.compare("base.na", "cand.na")          # -> dict
navalart.parts.get(1669)                        # 构件元数据
navalart.kit.scripts_dir()                      # 上游脚本目录
navalart.geometry()                             # native_geometry 模块
navalart.game.info()                            # 游戏安装与核心文件（可选）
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
| `Navalart_Stock_Construction_Parts.csv` | 667 条构件索引（664 原版件 + 3 个隐藏兼容件；编号/中英文名/尺寸/碰撞盒） | 选零件时 |
| `NavalArt_Agent_Kit/navalart-native-shipwright/` | 可移植技能包：`SKILL.md` + `references/` + `scripts/` | 需要分主题资料时 |
| `navalart/` | 本仓库的工具封装（CLI + 稳定 API） | 调工具时 |
| `docs/na-format.md` | `.na` 存档格式契约（元素/属性/编码/验收） | 解析或生成存档前 |
| `docs/game-core.md` | 游戏核心文件、版本核对、离线渲染/模拟边界 | 需要游戏数据时 |
| `docs/repo-index.md` | 活跃区 vs 历史归档（`work/`、`outputs/` 不要通读） | 第一次进仓库时 |
| `docs/shipbuilding-workflow.md` | **造船主线**：读底稿→选件构造→验收→渲染→发布 | 开工第一步 |
| `docs/mission.md` | 项目使命：最大化 Agent 造船能力、多快好省、算力换人力 | 理解取舍原则 |
| `docs/iteration-guide.md` | 同舰多版本如何接续（history / new-case / STATE.md） | 接手已有船时 |
| `samples/minimal.na`、`samples/seam701.na` | 0 号单件、701 双件共享截面样例 | 做试验时 |
| `samples/freeform1669.na` | 真实存档提取的 1669 样例（离线结构验证，游戏内未验证） | 做 1669 试验时 |
| `examples/build_demo_ship.py` | 最小可运行造船示例（2×701 + 1×0 号） | 想快速看懂构造代码时 |
| `tests/` | Agent 接入层契约测试 | 改代码后 |
| `tools/sync_kit_docs.py` | 根目录文档 → 技能包快照的同步与漂移检查 | 改过上述文档后 |
| `work/<case>/` | 逐版本施工记录：脚本 + 输入副本 + STATE.md | 复现历史返工 |
| `outputs/` | 阶段性交付（存档/预览图，**不进 git**） | 查历史成品 |

**资料权威性**：根目录文档是唯一权威；`NavalArt_Agent_Kit/.../references/project/`
下的同名文档是生成快照（会做链接扁平化），不要直接改那几份。改完根目录文档后跑：

```powershell
python tools/sync_kit_docs.py --write   # 重生成快照
python tools/sync_kit_docs.py --check   # CI 会跑这个，必须为 0
```

该目录的 `AGENTS.md` 是指针文件，指向本文件。

## 4. 工程硬性约定（不可协商）

- 本项目今后交付的 701 号顶点编辑船体全都要求 ABCD 面朝前。船上零件以存档舰艏方向为前，独立组合件以导出时约定的前向为前。适用于生成、返工、镜像、阵列和组装后的结果。
- 从最终 `.na` 或 `.napart` 回读 701 顶点并应用实际变换，逐件确认 ABCD 面朝前，且其平均前向坐标大于对侧 I–IV 面。项目常用舰艏方向为 `+Z`，使用前以当前存档坐标为准。
- 所有 701 号件的吸附容差统一为 `0.001` 米（1 毫米）。用实际世界坐标计算对应顶点的三维距离，距离超过阈值时按接缝另行修整。
- 701 件放置时 **AB 与 I、II 点默认在 `+Y` 方向**（AB 在上、CD 在下；I、II 在上、III、IV 在下），以免上下颠倒。`make_vertex_hull` 默认强制校验 `require_y_up=True`；`navalart verify` 逐件校验本地 y 顺序（`ordering_701`）与世界坐标旋转/负缩放倒置（`inversion_701`）。
- 专用于涂装的附加方块和薄片统一关闭物理计算，最终存档逐件回读确认 `ignorePhysics="true"`。直接改色的承重外板、甲板和上层结构沿用自身物理属性。优先复用原件和共用色界，尽量减少涂装净增件数。
- 后续新建或返工的缆线统一用原版 251 号缆绳件。按实际世界坐标设置两端与直径，并从成品回读端点。锚链仍使用原版链节件。
- 建模、减件与验收案例见 [Navalart_Building_Handbook.md](Navalart_Building_Handbook.md)，其他项目约定见 [Navalart_Project_Notes.md](Navalart_Project_Notes.md)。

## 5. 验证契约

1. **默认闸门是 `navalart verify`**：结构审计 + 701 朝向/体积/上下顺序 + 件数上限，
   一次给结论；目录可批量。硬性约定用
   `--check-seams --check-livery --check-cables --check-anchor-chain` 一并校验。
   `navalart audit` 用于更细的结构排查。
2. **比底稿与候选用 `navalart compare`**，件数上限用 `--max-parts`，新增件用 `--max-added`。
3. **写回现场存档只走 `navalart publish`**：它要求提供开工时记录的 `--expected-sha256`，
   若目标已被改动会直接拒绝，不允许刷新哈希绕过。
4. **验收以最终文件回读为准**，不以建模过程中的中间结果为准。
5. 未做的事要写明：游戏内加载、碰撞、浮力、水线等实测不在本仓库的离线验证范围内。

## 5.1 常见问题

- **`git` 报 dubious ownership**：E: 盘为 exFAT，不记录属主。执行
  `git config --global --add safe.directory '<仓库路径>'` 即可。
- **终端显示乱码**：文件本身是合法 UTF-8（2388 个已审计），多为 PowerShell 5.1 控制台
  cp936 所致，改用 PowerShell 7 或 `chcp 65001`。
- **找不到游戏**：`navalart game info` 返回 `passed:false` 属正常（CI 也未装游戏）；
  用 `--install` 或 `NAVALART_INSTALL` 指定路径。

## 6. 提交约定

- 只有 `.md` / `.py` / `.csv` / `.ps1` / `.toml` / `.yml` 类文本资产入库。
- `.na`、`.png`、`.zip`、`.npz`、`deps/`、`.venv/` 一律不入库；例外见 `.gitignore` 末尾。
- 提交前跑 `pytest`；改动涉及存档结构时附上 `navalart audit` 的 JSON 结果。
- **迭代接续**：接手已有船只先跑 `navalart history --ship <名>`，用 `navalart new-case`
  开下一版并写 `STATE.md`；详细流程见 [docs/iteration-guide.md](docs/iteration-guide.md)。
- 单个大文件确需入库时用 `git add -f`，并在提交信息里说明理由。
