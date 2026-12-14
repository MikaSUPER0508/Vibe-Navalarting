# 阿拉斯加 V3.3

`alaska_shaft_braces/Alaska_Hull_V3.3.na` 是可在 NavalArt 编辑的原生存档。以玩家最近保存的 V3.2 为起点，原有 1774 个零件原样保留。V3.3 有 1984 件，上限为 2000 件。

- 左右螺旋桨轴各用 9 个 0 号件，按 `vehicle#usn_cgn_alaska_2` 的轴线与截面制作。为贴合现有船壳，轴套的入壳端沿 Z 方向增加了 4.30 米。
- 挡浪板内侧每舷 15 块斜撑，按现有外板内法线定位，撑脚接入现有甲板。
- 参考原甲板贴图 UV，补了飞行区边框、中心线、着舰圆、引导虚线、作业区和安全警戒线。157 个划线件均关闭物理计算，另补 5 个低矮甲板附件。
- `Preview.png` 展示轴系和斜撑，`Paint_Preview.png` 展示甲板划线。离线预览略去两个 115 号零件，存档保留这两个零件。离线检查覆盖轴段接缝、斜撑接合、701 朝向和划线落座。游戏内加载尚未检查。

`input.na` 是 V3.2 原始备份。`Build.json` 存有参考 ZIP 和 OBJ 的哈希、68.81 倍缩放、零件编号和布置数据。`Verification.json` 和 `Structure.json` 记录本次检查，`Installation.json` 记录独立安装的模型路径及哈希。

如需复建，请安装 Python 3.11 或更新版本以及 NumPy、SciPy、Pillow。把原始 `阿拉斯加.zip` 放在当前用户的 Downloads，或通过 `ALASKA_OBJ_ARCHIVE` 提供其路径。在解包目录运行 `py -X utf8 alaska_shaft_braces/revise.py`。

如需重绘离线预览，请另外安装 UnityPy，用 `NAVALART_DATA` 指向本地游戏的 `NavalArt_Data` 目录。依次运行 `py -X utf8 alaska_v3/prefab.py`、`py -X utf8 alaska_faces/prefabs.py` 和 `py -X utf8 alaska_shaft_braces/check.py`。交付包中的现成存档和预览可以直接使用。
