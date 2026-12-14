# NavalArt 项目经验与 Agent 技能

整理于 2026-12-03。适用于按 OBJ 制作或返工 NavalArt 原生 `.na` 船体、上层结构和 `.napart` 组合件，也适用于减件、涂装和离线验收。

## 交给另一个 Agent

在支持 Codex Skill 的环境，把整个 `navalart-native-shipwright` 目录放进技能目录，启动新会话后调用 `$navalart-native-shipwright`。如果已有同名技能，可直接把这份导出目录作为本次会话的输入。普通 GPT 或其他 Agent 可直接读取 [SKILL.md](navalart-native-shipwright/SKILL.md)，按任务打开其中链接的资料。请让 Agent 能访问完整文件夹，以便读取脚本、原版件 CSV 和案例记录。

可以随任务发这段话：

> 请读取这套 NavalArt 技能和项目约定。用我指定的 OBJ 和当前存档制作原生零件。先实读底稿、核对尺度和舰艏方向，然后按本轮改动范围和件数上限施工。交付前从最终文件回读 701 朝向、接缝、涂装物理和缆线端点，并说明离线与游戏内各自完成了哪些验证。

提供本轮 OBJ 或几何参考、底稿 `.na` 或 `.napart`、需要保留或返工的范围。模型有贴图或模组依赖时，提供实际使用的贴图和样件。历史案例的尺寸、缩放倍率、件数上限及安装位置按各自阶段理解。

## 文件入口

- [项目约定](navalart-native-shipwright/references/project/AGENTS.md)记录 701 朝向、1 毫米吸附、公用色界、涂装物理和 251 缆线。
- [建模手册](navalart-native-shipwright/references/project/Navalart_Building_Handbook.md)覆盖船体、甲板、舰桥、围板、轴舵、减件和验收。
- [项目经验](navalart-native-shipwright/references/project/Navalart_Project_Notes.md)、[涂装研究](navalart-native-shipwright/references/project/Navalart_Livery_Study.md)及[原版构造件表](navalart-native-shipwright/references/project/Navalart_Stock_Construction_Parts.csv)供选型和复用案例时查阅。
- [案例与复现入口](navalart-native-shipwright/references/project-handoff.md)收录雷暴结项回读，并说明怎样生成两个共截面的 701 实体来检验工具。

结构清点和版本差异工具使用 Python 标准库。实际网格、组合件边界和示例需要 NumPy。离线渲染另用本机 Blender。资料中的历史源 OBJ、游戏存档、模组及部分阶段附件需在原工程或素材库另取。
