# GEMINI.md · Gemini / Antigravity 入口

本仓库面向所有 Agent，不区分模型。请按以下顺序阅读：

本仓库**以造船为主，其他功能为辅**；项目使命见 [docs/mission.md](docs/mission.md)。
请按以下顺序阅读：

1. **[docs/shipbuilding-workflow.md](docs/shipbuilding-workflow.md)** —— 造船主线五步：读底稿→选件构造→验收→渲染→发布
2. **[AGENTS.md](AGENTS.md)** —— 工作契约：开工三步、命令表、仓库地图、验证契约、硬性约定
3. **[docs/na-format.md](docs/na-format.md)** —— `.na` 存档格式契约（元素/属性、0/701/1669 差异、编码）
4. **[docs/game-core.md](docs/game-core.md)** —— 游戏核心文件位置、版本核对、离线渲染/模拟边界
5. **[docs/iteration-guide.md](docs/iteration-guide.md)** —— 同舰多版本接续（history / new-case / STATE.md）

开工命令：

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
navalart doctor     # 全 ok 再动手
pytest              # 全绿
```

判据：所有输出是 JSON，**只有 `passed` 是判据**；报告恒带 `game_runtime_test: false`。

**Blender 是必需项**：人类监督操作或交付时的渲染与预览验收要用 Blender
（`navalart render FILE --out DIR`）；仅无头 Agent / CI 可跳过渲染项。

样例存档：`samples/minimal.na`（0 号单件）、`samples/seam701.na`（两个 701 件共享截面）。
