# 外部 Agent 验收记录

记录其他模型/Agent 对本仓库可用性的独立审阅，作为「别人能不能用」的证据。

## 2026-12-14 · Gemini（网页版）审阅仓库结构

- **方式**：把公开仓库地址交给 Gemini，让它审阅文档与目录结构。
- **结论（用户转述的 Gemini 反馈）**：
  1. 根目录下有 `work/`、`outputs/`、`OUTPUT/` 三个历史施工归档，新接手的开发者或
     Agent 容易分不清主次，建议在根目录给一份短索引，或在 README 标明哪些是历史归档、
     日常开发应关注 `navalart/`、`NavalArt_Agent_Kit/` 与当前工作区。
  2. 根目录未见 LICENSE，若打算对外开放协作建议补充。
- **采纳情况**：
  - 第 1 条已采纳：新增 `docs/repo-index.md`（活跃区 vs 历史归档），README / AGENTS /
    llms.txt 均已链接。
  - 第 2 条已采纳：新增根目录 `LICENSE`（研究用途，禁止再分发游戏衍生资源）。
- **备注**：Gemini 审阅的是较早的提交，其提到的目录规模数字以当前仓库为准。

## 待完成

- **本机 Gemini CLI（agy）的冷启动实测**：仅凭公开 URL 复述开工命令、`passed` 判据与
  1mm 吸附铁律。2026-12-14 18:33 调用时遇到 `RESOURCE_EXHAUSTED (429)`，配额约在
  2026-12-16 15:13（Asia/Shanghai）重置。
- **Gemini 复核文档**：`docs/na-format.md`、`docs/game-core.md`、本索引，检查是否有
  与仓库脚本矛盾的表述（配额恢复后执行）。
