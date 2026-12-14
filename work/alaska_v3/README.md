# 阿拉斯加 V3

以游戏存档目录中的 `Alaska_Hull_V2.na` 为底稿。OBJ 几何依据为 `vehicle#usn_cgn_alaska_2`，沿用 68.81 倍和 +Z 艏向。

V3 共 1,487 件。艏挡板尾端按 OBJ 的实际边线取形，弧线分段曲面接到 V2 甲板和前方挡板。上层建筑毛胚包括舰桥、后部平台、机库主体和主桅。机库的艉开口保留，舰桥窗、栏杆和雷达留待细化。主桅圆杆、撑杆与圆平台使用 40 件 0 号件，落在上层主体上的五处桅脚均经实际端面检查。新增上层建筑使用热键 0。

| 游戏零件 | 数量 | 落座 |
| --- | ---: | --- |
| 255 Mark 71 | 1 | 原存档炮移到 OBJ 炮座轴线，实际轴心 Z=67.57142 米 |
| 302 Mk26 | 2 | 前后甲板中轴，落点按可用甲板范围近似定位 |
| 249 鱼叉 | 2 | 前部两舷低甲板，沿两舷凹位布置 |
| 192 密集阵 | 2 | 中段左右翼台 |

武器安装面来自本机 NavalArt 预制件的离线网格。各基础面的落座和存档 701 的 ABCD 朝向已回读检查。游戏内加载和武器运行待验证。

## 复现与恢复

`alaska_v3/input.na` 是本次 V2 快照。模型只改了原 V2 中两个挡板尾端和一门 255 炮，其他为新增件。用 `Build.json` 查看零件对应、源 OBJ 哈希和安装点。

通过环境变量 `ALASKA_OBJ_ARCHIVE` 指定源压缩包，通过 `NAVALART_DATA` 指定本机游戏的 `NavalArt_Data` 文件夹。下列命令使用 Python、NumPy、SciPy、Pillow、Trimesh 和 UnityPy。预制件几何由本机游戏读取。

```text
python -X utf8 alaska_v3/prefab.py
python -X utf8 alaska_v3/sculpt.py
python -X utf8 alaska_v3/check.py
```
