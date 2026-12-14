# 阿拉斯加 V3.4

以玩家手改后的 `Alaska_Hull_V3.3.na`（1982 件）为底稿。V3.4 是可直接在 NavalArt 编辑的原生存档，总计 2107 件，上限 2300 件。

- 封闭机库后口，加入实体舱壁、关闭的库门、门框、门楣和进近灯。在现有甲板、侧壁及顶板上定位闭合边界。
- 按 `vehicle#usn_cgn_alaska_2` 的四个阵面使用原版 306 号 AN/SPY-1。现有舰桥斜面与 OBJ 有少量差异，使用缩放后的原版方块做贴合过渡座。四个圆盘指挥仪平台各用一件 726 号平滑圆柱，原 64 根拼圈细杆移除。
- 主桅补上原版格栅、栏杆、斜撑、天线、球罩、排气管和索具。部分梯脚按存档现有平台高度调整。斜梯用 318、1245，固定梯用 796、858。四个小艇吊架用拉伸的平滑圆柱和方块拟合原 OBJ 挂点。另补水密门、救生圈、通风帽和小型探照灯。
- 双轴各有前后两组 V 形支撑，每组由一件平滑圆柱抱箍及两件支柱组成。可见轴段、轴位置和螺旋桨取自玩家 V3.3。

`alaska_v34/Build.json` 记录来源哈希、零件索引、零件编号以及增删范围。所有新增件均为原版件，100 个被替换的旧件来自雷达拼圈、小艇吊架和舱门。`Verification.json` 记录离线几何检查，`Structure.json` 记录存档对比。`input.na` 是安装前的 V3.3 备份。游戏内加载尚未检查。

如需重建，请安装 Python 3.11 或更新版本及 NumPy、SciPy、Pillow、UnityPy。通过 `ALASKA_OBJ_ARCHIVE` 指定原 68.81 倍参考模型压缩包的路径，或把原 `阿拉斯加.zip` 放在用户 Downloads。用 `NAVALART_DATA` 指向本地游戏的 `NavalArt_Data`，依次运行 `py -X utf8 alaska_v3/prefab.py`、`py -X utf8 alaska_faces/prefabs.py`、`py -X utf8 alaska_v34/stock_v34.py`、`py -X utf8 alaska_v34/build_v34.py` 和 `py -X utf8 alaska_v34/check_v34.py`。正式模型和预览均已随包提供。
