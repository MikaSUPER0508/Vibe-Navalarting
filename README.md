# Vibe-Navalarting

**[在线查阅建造指南与操作手册](https://mikasuper0508.github.io/Vibe-Navalarting/)**

[![CI](https://github.com/MikaSUPER0508/Vibe-Navalarting/actions/workflows/ci.yml/badge.svg)](https://github.com/MikaSUPER0508/Vibe-Navalarting/actions/workflows/ci.yml) · Python 3.11+ · [研究用途许可](LICENSE)

**用 OBJ 或已有存档制作可在 NavalArt 中继续编辑的船体、上层结构和组合件。** 仓库提供图解、建造手册和 Python 工具，帮助你从切站放样开始，一直检查到最终存档里的每条接缝。

[建造手册](Navalart_Building_Handbook.md)　·　[运行示例](#快速开始)　·　[排查问题](docs/工程经验索引.md)　·　[Agent 接入](#agent-接入)

> **作者寄语**　有些人不愿意接受 AI，那是人的问题

## 按任务找方法

| 要做什么 | 从哪里开始 | 重点检查 |
|---|---|---|
| 从 OBJ 造船或接手旧档 | [造船流程](docs/shipbuilding-workflow.md) · [存档格式](docs/na-format.md) | 比例、舰艏、中纵面、用户手改范围 |
| 修船壳、收艏艉、开锚洞 | [分站与锚洞图解](docs/船体与锚洞指南/指南.md) · [验收单](docs/船体与锚洞指南/验收模板.md) | 截面顺序、共享边、槽底两坡、管道净空 |
| 生成舰桥、平台、栏杆与舭龙骨 | [结构建模](Navalart_Building_Handbook.md) · [USD 与 HD 联合建模](docs/USD-HD.md) | 安装面、柱脚、转角、通道和活动范围 |
| 做迷彩、舷号、舰名与水尺 | [曲面分色](Navalart_Livery_Study.md) · [船体写字](docs/船体写字与涂装.md) | 两舷独立读序、字腔、曲面贴合和旧标记保护 |
| 调整吃水、浮力或配重 | [物理水线指南](docs/waterline-adjustment-guide.md) | 先实测标定，求出目标排水与 HP 的可行范围 |
| 减件、修缝或接续返工 | [故障定位](docs/工程经验索引.md) · [版本接续](docs/iteration-guide.md) | 对照原档，复核几何并集、编组、对舷和物理属性 |

### 船体切站图解

平直段先用长板。在段内四分点和中点复查轮廓，遇到曲率变化、真实折角或开口时再加站。锚坑的短站只延伸到受影响的板带。

<details>
<summary>展开四张剖面图，查看共边、斜艏、艉端和锚窝</summary>

![相邻外板共用端边、斜艏按层收口、方艉与圆艉的区别、锚窝局部分站](docs/船体与锚洞指南/切面示意.svg)

[打开原图](docs/船体与锚洞指南/切面示意.svg) · [逐步施工与复测](docs/船体与锚洞指南/指南.md)

</details>

## 快速开始

在仓库根目录用 PowerShell 运行。以下示例只用仓库样本和新生成的文件，无需启动游戏。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
navalart doctor
```

**先检查一条接缝。** [双件样本](samples/seam701.na)包含两件 701。打开报告，确认顶层 `passed` 为 `true`、`failed` 为空，再查看逐文件结果。

```powershell
navalart summary samples/seam701.na
navalart verify samples/seam701.na --check-seams
```

**再生成一条 10 米演示船体。** [示例脚本](examples/build_demo_ship.py)用两件 701 共用一道截面，再加一个 0 号烟囱。脚本会拒绝覆盖已有文件，重复运行时请换一个输出文件名。

```powershell
python examples/build_demo_ship.py demo.na
navalart audit demo.na
navalart verify demo.na --check-seams
```

### 从样本到自己的存档

下表中的输入、输出路径按实际文件替换。放样站数只是初始值，最终按实测轮廓误差调整。

| 用途 | 命令 |
|---|---|
| 查原版零件 | `navalart parts --purpose 栏杆` |
| 从 OBJ 生成候选船壳 | `navalart loft hull.obj hull.na --stations 12` |
| 比较原档与候选 | `navalart compare base.na candidate.na` |
| 检查接缝、涂装、缆线与锚链 | `navalart verify candidate.na --check-seams --check-livery --check-cables --check-anchor-chain` |
| 用 Blender 输出预览 | `navalart render candidate.na --out previews` |
| 整理验收记录与实机待测项 | `navalart acceptance candidate.na` |

用 `navalart --help` 查看完整命令。人工监督和交付时需用 Blender 复核预览，无头环境或 CI 缺少 Blender 时可跳过渲染并注明。离线检查通过后，仍要在游戏里单独确认加载、材质、碰撞、运动和水线。

## 选件与交付检查

| 原生件 | 适用结构 | 从成品回读什么 |
|---|---|---|
| **0** 可调船体 | 规则板带、圆杆、锥台、围板 | 端环、曲率、变换后的接触边 |
| **701** 顶点编辑船体 | 斜外板、异形过渡、孔边 | ABCD 朝向、正体积、实际三角面和三维缝差 |
| **1669** 自由船体 | 连续变截面船壳、整流罩、舭龙骨 | 插值后的表面、端部和根边贴合 |
| **251** 原版缆绳 | 吊索、拉线等缆线 | 世界坐标两端与直径。锚链使用原版链节 |

**以最终 `.na` 或 `.napart` 为准。** 逐件应用实际变换，确认 701 的 ABCD 面朝前，平均前向坐标大于 I–IV 面。装船件按存档舰艏定向，独立组合件按导出前向。对应顶点的三维距离须 **≤ 0.001 m**。例如两轴各差 0.8 mm，合成距离约为 1.13 mm，仍需修缝。

- **镜面对称**　先用非对称地标校准舷向，再逐区核对两舷。记录漏件、方向错误和有依据的单侧例外。
- **涂装物理**　附加的专用涂装片逐件确认 `ignorePhysics="true"`。直接改色的承重件保留原物理属性。
- **保护手改**　从当前指定档建立副本，核对实例、编组和范围外差异。发布前保留原档和验收记录。

## Agent 接入

先读 [AGENTS.md](AGENTS.md) 确认交付约定，再从 [SKILL.md](NavalArt_Agent_Kit/navalart-native-shipwright/SKILL.md) 选择操作方法。独立使用时保留[完整技能目录](NavalArt_Agent_Kit/navalart-native-shipwright)，其中包含参考资料和脚本。

[项目目标](docs/mission.md) · [仓库地图](docs/repo-index.md) · [机器可读索引](llms.txt) · [Agent 验证](docs/agent-validation.md) · [游戏文件边界](docs/game-core.md)

<details>
<summary>维护指南与运行测试</summary>

在根目录手册或 `docs/` 更新方法。把适用条件、操作步骤、常见错误和复验方法写进指南，单舰版本、参数与交付记录留在独立档案。使用[同步脚本](tools/sync_kit_docs.py)生成技能包资料并检查差异。

```powershell
python tools/sync_kit_docs.py --write
python tools/sync_kit_docs.py --check
python -m pytest -q tests NavalArt_Agent_Kit/navalart-native-shipwright/scripts
```

</details>

## 仓库边界与许可

仓库收录操作指南、源代码、零件索引和[最小样本](samples)。成品存档、预览图和交付压缩包默认保留在本地。

文档、脚本和数据仅供个人学习、研究与 NavalArt 建模参考。游戏本体资源不得再分发。详见[研究用途许可](LICENSE)。

## 独立技能运行包

从 [GitHub Releases](https://github.com/MikaSUPER0508/Vibe-Navalarting/releases) 下载独立压缩包，解压后阅读 START_HERE.md。包含技能、CLI、原版零件数据集、样本和验收工具。[本地启动说明](docs/独立技能包启动.md)。
