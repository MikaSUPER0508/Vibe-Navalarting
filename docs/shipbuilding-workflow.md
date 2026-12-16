# 造船主线：从参考到交付

**本仓库以造船为主，其他功能为辅。** 造船 = 按参考（OBJ / 现有存档）制作或返工
NavalArt 原生船体、上层结构与组合件；工具（构件查询、游戏定位、伤害公式复算）
都服务于这条主线。

主线五步：**读底稿 → 选件与构造 → 离线验收 → 渲染复核 → 安全发布**。

## 0. 分工：主 vs 辅

| 角色 | 入口 |
|---|---|
| **主** · 构造 | `NavalArt_Agent_Kit/.../scripts/native_geometry.py`（`make_round_hull`、`make_vertex_hull`） |
| **主** · 审计与比对 | `navalart verify`（一锤定音）、`navalart audit`、`navalart compare`、`navalart summary` |
| **主** · 渲染复核 | `navalart render`（Blender，人类监督操作时的刚需） |
| **主** · 发布 | `navalart publish`（要求开工时记录的原始 SHA-256） |
| **主** · 放样 | `navalart loft OBJ OUT`（切站 → 701 / 1669） |
| 辅 · 查原版件 | `navalart parts` / `navalart part ID` |
| 辅 · 游戏核心与版本 | `navalart game info` |
| 辅 · 伤害/装甲复算 | `navalart sim ap`、`navalart sim torpedo` |

## 1. 读底稿

```powershell
navalart doctor                              # 环境自检
navalart summary 底稿.na                      # 件数、类型分布、编组、警告
# 记录 sha256 与件数——发布时 publish 会用它防止覆盖用户改动
```

同时读 `AGENTS.md` 的工程铁律与 `Navalart_Building_Handbook.md` 的开工顺序：
先定几何依据与当前底稿，再把模型对齐到存档（轴向、艏艉、纵向基准、中心面、
水线、甲板标高），再分任务、分件数。

## 2. 选件与构造

| 构件 | 适用 | 要点 |
|---|---|---|
| 0 号 | 直圆杆、椭圆梁、锥台、规则梯形板 | 规则形体优先；构造后回读网格 |
| 701 | 不规则八顶点实体、斜外板、扭曲过渡 | **ABCD 面必须朝前**；吸附容差 `0.001 m` |
| 1669 | 连续变截面的封闭体（主船体、整流罩） | 关键处加截面（本仓库暂无样例与构造器） |

构造代码模板见 `examples/build_demo_ship.py`：两段 701 共享截面 + 一个 0 号烟囱。

```powershell
python examples/build_demo_ship.py demo.na
```

硬性规则（不可协商）：

- 701 逐件回读确认 ABCD 朝前、平均前向坐标大于对侧 I–IV。
- 701 放置时 **AB 与 I、II 点默认在 `+Y` 方向**（AB 在上、CD 在下；I、II 在上、III、IV 在下；`make_vertex_hull` 默认校验 `require_y_up=True`，`verify` 校验 `ordering_701` 与 `inversion_701`），以免颠倒。
- 左右：A、C 在 `+X` 侧，B、D 在 `-X` 侧（I、III 在 `+X`，II、IV 在 `-X`）；左右对调会反转绕序。
- 701 顶点吸附容差 `0.001 m`。
- 纯涂装薄片 `ignorePhysics="true"`；承重件沿用自身物理。
- 缆线用原版 251 号件，锚链用原版链节件。

## 3. 离线验收

```powershell
navalart verify demo.na                       # 一锤定音：默认必跑
navalart verify demo.na --check-seams --check-livery --check-cables   # 硬性约定全开
navalart acceptance demo.na --out acceptance/                        # 验收记录（离线 + 游戏内待测清单）
# 人类实测后记录结论并附证据（截图/日志会被复制进 evidence/ 并记 SHA-256）：
navalart acceptance demo.na --out acceptance/ --game-tested "加载/海试正常" `
  --evidence shots/side.png --evidence logs/game.log
navalart audit demo.na                        # 结构审计
navalart compare 底稿.na demo.na --max-parts N --max-added N
navalart render demo.na --out previews        # Blender 渲染（人类监督时刚需）
```

四条硬性约定已可用 `verify --check-seams --check-livery --check-cables --check-anchor-chain`
自动校验（锚链为启发式）。接缝检查现在也看 T 型（顶点落在别的件棱/面上）与 0 号件，
刻意预留的缝隙用 `--seam-allow-gap 0.005` 放行；1669 目前无法离线取网格，会在
`unsupported_types` 里标出来。

### 从 OBJ 起步（最小通用放样）

```powershell
python examples/build_demo_ship.py demo.na       # 手写例子
navalart loft hull.obj hull.na --stations 12 --layers 8 --method feature   # 高精度：特征线层位+分层
navalart loft hull.obj hull1669.na --mode 1669   # OBJ 切站 → 一个 1669 自由船体
```

`loft` 按 Z 切站；每站用截面凸包在多个 y 层位求半宽，逐层生成 701（梯形分层近似），
层数越多越贴近曲面（实测圆柱截面：2 层误差约 36%，8 层约 6%，16 层约 3.5%）。
`--method adaptive` 在截面突变处自动加站；`--method feature` 先做同样的自适应纵向加密，
再抽取截面凸包经 Douglas-Peucker 简化后的特征点，合并为全局层位（对齐龙骨/舭折/甲板边等真实高度）再分层。
高精度船型仍需在案例目录里做特征线拟合。
1669 生成器只做过离线审计，未在游戏内加载验证。

验收以**最终文件回读**为准，不以建模时的中间结果为准。离线结论只说明结构、
几何与公式复算成立，不等同游戏内加载通过。

## 4. 安全发布

```powershell
navalart publish --candidate demo.na --target <现场存档> `
  --expected-sha256 <开工时记录的哈希> --backup-dir backups/<新目录>
```

目标在施工期间被改动时 `publish` 会直接拒绝；**不要刷新哈希绕过**。

## 5. 交付说明

报告里 `game_runtime_test` 恒为 `false`。交付时分开写：

- 已完成的离线项：结构审计、比对、701 朝向与吸附、渲染复核、公式复算；
- 未做 / 待实测：游戏内加载、碰撞、浮力、水线、材质观感、运行时行为。

## 常见返工入口

| 项目 | 位置 |
|---|---|
| 施里芬当前迭代 | `work/schlieffen_v53/` |
| 历史案例（只查不通读） | `work/<case>/STATE.md` |
| 参考存档与交付 | `outputs/`（成品本地留存，不入库） |
| 原版零件选型与放置 | `navalart parts --purpose …` 查数据集；`navalart place BASE OUT --id … --instance-id …` 或 `navalart.stock.make/append`；功能件用 `--template` 从现有存档取样件 |
| 格式契约 | `docs/na-format.md` |
| 游戏文件与离线边界 | `docs/game-core.md` |
| 目录主次 | `docs/repo-index.md` |

## 迭代接续（同舰多版本）

同一艘船常有 v1→v53 的多版迭代。接手时：

```powershell
navalart history --ship schlieffen     # 找最新版与各版 STATE.md 标题
navalart new-case schlieffen 54 --note "下一轮要求" --from work/schlieffen_v53
```

新目录自带 `STATE.md` 模板；流程与命名见 [iteration-guide.md](iteration-guide.md)。
批量迭代用 `navalart batch verify work/<ship>_v*` 并行过检。
版本链完整性用 `navalart history --check` 检查（CI 默认开启）。
相邻版本差异：`navalart version-diff schlieffen --markdown diff.md`
