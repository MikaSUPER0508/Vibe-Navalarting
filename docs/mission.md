# 项目使命：最大化 AI Agent 的 NavalArt 造船能力

**一句话**：多快好省地帮用户完成 NavalArt 船只存档的还原与构造，让 Agent 用算力优势
轻松完成人类手工难以实现的复杂工作。

## 为什么存在这个仓库

NavalArt 的船只存档（`.na`）动辄数千件零件，手工还原与返工成本极高。AI Agent 的
优势在于：批量、不知疲倦、能精确复算几何与数值。本仓库把知识、规则、工具和样例
组织成 **Agent 能直接接手并自验证** 的环境。

## 重心（按重要性排序）

1. **造船为主**：还原/构造 `.na`（船体、上层、组合件、涂装、减件）。构件查询、
   游戏文件定位、伤害公式复算等只作为辅助。
2. **Agent 优先**：确定性 CLI、JSON 输出、退出码、批量路径、零交互；`passed` 是唯一判据。
3. **算力换人力**：一次验收成百上千个存档、参数化放样、镜像/阵列/接缝/件数预算
   交给脚本，避免人工逐件操作。
4. **多快好省**：复用构件索引与样例，减少游戏内试错；离线先把结构、几何、规则验干净。
5. **可复现可度量**：哈希、样例、CI、外部 Agent 验收记录；离线结论与游戏内实测分开陈述。

## 这如何约束仓库

| 约束 | 体现 |
|---|---|
| 入口先讲造船 | 根目录 `docs/shipbuilding-workflow.md` 为第一阅读项 |
| 规则写成可执行判据 | `navalart verify`：结构 + 701 朝向/体积/上下顺序 + 件数上限 |
| 默认闸门 | 验收默认跑 `verify`，写回只走 `publish`（`--expected-sha256` 防覆盖） |
| 辅助能力不喧宾夺主 | `parts`/`game`/`render`/`sim` 均标注为辅助，服务于造船与验收 |
| 样例必须合规 | `samples/seam701.na` 按项目 701 约定生成，测试保证逐字节可复现 |
| 外部 Agent 验收 | `docs/agent-validation.md` 记录 Gemini 等外部模型的审阅与采纳 |
| 迭代连续性 | `navalart history` / `new-case` + `STATE.md`：每版可接续、可复现（见 `docs/iteration-guide.md`） |

## 衡量方式（建议指标）

- 一个还原/构造任务的总耗时、需要人类介入的次数；
- 一次通过 `navalart verify` 的比例（首次通过率）；
- 离线验收通过后，游戏内返工/报错的次数；
- 批量任务规模（一次验收/批处理的存档数、零件数）。

## 当前能力与下一步

**已有**：`verify` / `audit` / `compare` / `publish` / `render` / `summary` / `parts` /
`game` / `sim`、0 与 701 的构造原语与样例、143 个离线测试、CI（Windows/Linux × 3.12–3.14）。

**已完成（2026-12-14 追加）**：
- `verify --check-seams`（0.001 m 跨件吸附）、`--check-livery`（涂装物理）、`--check-cables`（251 缆线）；
- 世界坐标下的旋转/负缩放倒置检测（`inversion_701`）；
- `navalart loft` OBJ→701/1669 通用放样与 `samples/freeform1669.na`。
- `verify --check-anchor-chain`、`navalart batch verify/loft` 并行流水线、
  `navalart history` / `new-case` 迭代版本链接续、loft 梯形截面与自适应切站。
- 分层特征截面放样（`--layers`）、`navalart acceptance` 验收记录、
  `navalart history --check` 版本链完整性检查（已接入 CI）。
- 特征线层位放样（`--method feature`）、验收证据回填（`acceptance --evidence`）、
  相邻版本差异摘要（`navalart version-diff`）。

**下一步**：
1. 连续曲面拟合（样条/贝塞尔截面，替代分段梯形）；
2. 游戏日志/截图的自动抓取与解析（当前由人手动提供证据）；
3. 批量对同舰多版本自动生成差异报告（当前逐对调用 version-diff）。
