# 项目资料与复现入口

## 工程资料

- [项目约定](project/AGENTS.md) · 本项目通用交付标准。
- [建模手册](project/Navalart_Building_Handbook.md) · 从 OBJ 切站、定共用截面、选原生件、修缝到终版验收。
- [项目经验](project/Navalart_Project_Notes.md)和[涂装研究](project/Navalart_Livery_Study.md) · 分舰规则、错误案例、UV 采样、原板改色及饰面减件。
- [原版构造件表](project/Navalart_Stock_Construction_Parts.csv) · Steam Build 26890371 的 667 条记录，选定原生件前核对当前客户端的预制件与脚本组件。

资料里保留的 `work/`、`outputs/`、`OUTPUT/` 和其他未链接的历史附件路径，均相对原工程根目录或原文指定的位置。下方有链接的阶段报告随技能一并交付。报告里的历史路径用于追溯，实际运行使用本机当前输入的路径和哈希。

## 选择可迁移的做法

| 遇到的情况 | 可复用的方法与证据 |
| --- | --- |
| 水下艏段太碎，接缝多 | 先按连续线形减纵段，再合并相邻窄层。雷暴 V44 做到 44 件，回读接缝在 1 mm 内，抽样半宽差最大约 28 mm。把源形误差和接缝偏差分别量。 [V44 回读](project/OUTPUT/Grozovoi_V44/Verification.json) |
| 新建或替换缆线 | 用原版 251，按目标挂点写入世界端点及直径。雷暴 V47 的五段替换保留原有端点，逐件回读。 [V47 回读](project/OUTPUT/Grozovoi_V47/Verification.json) |
| 艉缘从低角度仍有漏缝 | 重取艉封板、槽壁和槽底的共用截面，保留双锚槽。分开验收接缝距离和不同视向的覆盖。 [V49 回读](project/OUTPUT/Grozovoi_V49/Verification.json) · [V49 对照图](project/OUTPUT/Grozovoi_V49/Grozovoi_V49_Stern.png) |
| 独立细长件做短了 | 从现有端面接续，沿 OBJ 的相邻对象追查同一连通体到真实终点。雷暴 V50 用这个方法补齐四条导轨，并保留前端抬升。 [V50 回读](project/OUTPUT/Grozovoi_V50/Verification.json) · [V50 对照图](project/OUTPUT/Grozovoi_V50/Grozovoi_V50_Deck_Guides.png) |
| 需减少参与物理的件数或调水线 | 按实际组件和用途核对物理属性，保留承重和功能件。先复算同一输入的质量与目标水线排量，再调质量和力矩。V52 为 4,688 件，3,567 件 701 朝艏，离线复算 3,600 吨。 [V51 逐件清单](project/OUTPUT/Grozovoi_V51/Parts_Physics.csv) · [V52 回读](project/OUTPUT/Grozovoi_V52/Verification.json) · [雷暴结项复盘](project/OUTPUT/Grozovoi_V52/雷暴项目结项与迭代复盘.md) |

雷暴各阶段的件数按当期输入口径读取。V52 有用户结项确认、成品哈希和离线配平记录，海试和碰撞实测尚无归档。圣文森特塔楼历史方案按[失败复盘](failure-regressions.md)使用。

## 运行一个双段 701 示例

从技能目录执行，输出路径用新的文件名。

```text
python -X utf8 scripts/demo_701.py Demo_701.na
python -X utf8 scripts/audit_na.py inspect Demo_701.na
```

示例用三道简化横截面生成前后相邻的两件全宽 701。两件共享同一道截面，序列化以后重新读取 XML，检查实际网格的正体积、ABCD 面朝 +Z、两端面的平均前向坐标和四组接点的三维距离。预期为 2 件 701，四组接点最大偏差为 0 米。该示例用于离线构造和回读；游戏导入由实际工程按需验证。

正式制作时，把示例里的三道横截面换成从已对齐 OBJ 取出的真实边界，并按要求保留折线和开口。将最终文件中的实例号和对应顶点登记为接缝配对表，再按同样的世界坐标方法取证。实例号、走向与顶点名称都从本轮实际成品确定。
