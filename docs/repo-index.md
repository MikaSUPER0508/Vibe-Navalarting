# 仓库目录索引：活跃区 vs 历史归档

根目录下有 200 多个施工子目录，新接手的 Agent 容易分不清主次。本索引把
「日常开发要动的地方」和「历史归档只查不用通读的地方」分开。

> 规模数字随施工推进变化，仅作量级参考。以 `git ls-files` 为准。

## 活跃区（改代码 / 加工具看这里）

| 位置 | 角色 | 说明 |
|---|---|---|
| `AGENTS.md`、`GEMINI.md`、`llms.txt` | Agent 入口 | 工作契约、判据、仓库索引 |
| `README.md`、`LICENSE` | 项目总览与许可 | 第一次接手读 |
| `navalart/` | **工具封装** | 稳定 Python API + `navalart` 命令行（15 个模块文件：审计/放样/迭代/批量/验收/原版件放置等） |
| `tests/` | 接入层测试 | 与上游 19 个用例合计 152 个离线用例 |
| `tools/` | 维护脚本 | `sync_kit_docs.py`：权威文档 → 技能包快照 |
| `docs/` | 面向 Agent 的契约 | `mission.md`（使命）、`shipbuilding-workflow.md`（**造船主线，先读**）、`na-format.md`（存档格式）、`game-core.md`（游戏文件边界）、`iteration-guide.md`（迭代接续）、本文件 |
| `samples/` | 可试验样例 | `minimal.na`（0 号）、`seam701.na`（701 双件）、`freeform1669.na`（1669） |
| `examples/` | 可运行示例 | `build_demo_ship.py`：2×701 + 1×0 号烟囱的最小造船闭环 |
| `.github/workflows/ci.yml` | CI | 8 个任务，含 3.12–3.14 × Win/Linux |
| `NavalArt_Agent_Kit/` | 技能包 | `SKILL.md` + `references/` + `scripts/`；根目录文档的**快照**也在这里 |
| `Navalart_Building_Handbook.md`、`Navalart_Project_Notes.md`、`Navalart_Livery_Study.md`、`Navalart_Stock_Construction_Parts.csv` | **根目录权威资料** | 改内容改这里，再跑 `python tools/sync_kit_docs.py --write` |

## 工作区（按船归档在 `work/`，根目录不放单舰文件）

| 位置 | 说明 |
|---|---|
| `work/schlieffen_v53/` | 施里芬当前迭代工作目录：构建脚本、审计脚本、STATE.md、候选 `.na`（存档本地留存，不入库） |
| `work/ship_docs/` | 单舰指导与历史交接文档（希尔德布兰德评估、施里芬构造指导/V33 指令书、圣文森特继续工作记录；通用经验已提炼至根目录手册） |

## 历史归档（只查，不通读）

| 位置 | 规模 | 内容 |
|---|---|---|
| `work/` | 约 200 个 case 子目录、1,700+ 已跟踪脚本 | 逐版本施工记录：构造脚本、`STATE.md`、检查报告；用 `navalart history` 看版本链 |
| `outputs/` | 约 100 个子目录、450+ 已跟踪脚本/说明 | 阶段性交付目录（存档/预览图本地留存） |

> 历史文档（经验库、手册、涂装研究、技能包说明）里还可能出现 `OUTPUT/` 路径；
> 大小写不同的 `OUTPUT/` 目录已于 2026-12-14 删除，只保留小写 `outputs/`，旧路径仅作追溯。

这三处的大量文件是一次性分析脚本，**不要全量通读**。需要查历史案例时按舰名/版本号
检索，例如：

```powershell
git ls-files work/ | Select-String "schlieffen_v42"
git grep -l "701" -- work/petro_v14_full_audit_20261121
```

## 不进 git 的内容

`.na` / `.png` / `.zip` / `.npz` / `deps/` / `.venv/` / `__pycache__/` 等一律不入库
（白名单策略见 `.gitignore`）。成品 `.na` 由作者挑选后走 GitHub Releases 或 Git LFS。

## 冷启动阅读顺序

1. `docs/mission.md` —— 使命与重心
2. `AGENTS.md` —— 契约与铁律
3. `docs/shipbuilding-workflow.md` —— 造船主线
4. `docs/na-format.md` —— 存档格式
5. `docs/game-core.md` —— 游戏核心文件与离线边界
6. `samples/*.na` + `navalart/` —— 动手试验
7. 需要具体型号经验时再进 `work/`、`Navalart_Project_Notes.md`
