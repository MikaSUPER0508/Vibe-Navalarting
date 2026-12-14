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

## 2026-12-14 19:04 · Gemini（桌面窗口）审阅 main @ `17708ed`

- **方式**：通过 Gemini 桌面窗口的协作会话发起；Gemini 读取公开仓库 `main` 分支，
  明确声明未修改任何文件。
- **结论**：
  1. 四份文档对 701 上下约定的表述核心一致；`shipbuilding-workflow.md` 未写「本地 y 坐标」
     与 `ordering_701`，`Navalart_Building_Handbook.md` 额外强调「与零件自身旋转无关」。
  2. 「ABCD 朝前」（世界坐标前向）与上下约定（本地 `vertexData` 的 y 顺序）区分清楚，
     但有两处边界歧义：本地通过而世界因旋转/负缩放颠倒；A/C 与 B/D 的左右归属未明文。
  3. 三个缺口：**P0** `navalart verify` 未进入主线命令表与验收流程；**P1** 「0.001 m 吸附」
     「涂装 ignorePhysics」「251 缆线」缺自动校验；**P2** 缺 OBJ→701/1669 通用放样封装与 1669 样例。
- **采纳**：
  - P0：`verify` 已列入 AGENTS、workflow、na-format、llms 的命令与验收步骤（默认为必跑闸门）。
  - 左右约定：A/C 在 `+X` 侧，B/D 在 `-X` 侧；已写入 na-format、workflow、Handbook、llms。
  - `ordering_701` 从「均值比较」加强为「均值 + 逐对（A↔C、B↔D、I↔III、II↔IV）」。
- **已追加完成（2026-12-14 19:30）**：世界坐标旋转/负缩放倒置检测（`inversion_701`）；
  `--check-seams`（0.001 m 接缝）、`--check-livery`（涂装物理）、`--check-cables`（251 缆线）；
  `navalart loft` OBJ→701/1669 放样与 1669 样例（离线审计通过，游戏内未验证）。
- **仍未做**：锚链使用原版链节件的自动校验；批量还原/构造流水线；高精度特征线拟合放样。
