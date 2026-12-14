# 阿拉斯加 V3.6

以玩家手改后的 `Alaska_Hull_V3.5.na` 为底稿，共 2484 件。V3.6 成品 2528 件，上限 2600。原生存档、输入备份和局部预览在 `alaska_v36` 目录。

- **红标船体**以机库下缘两端为基准，让 #1338、#1340、#1342 的上口和两舷侧墙共用真实外缘。相邻 701 的接点按世界坐标核对。
- **绿标雷达位**将两面 306 号 AN/SPY‑1 直接安到现有斜面上，移除两块垫高件。阵面宽高沿用底稿。
- **栏杆和飞行甲板**从玩家参考段提取外缘退距。栏杆柱脚与实际甲板及机库顶贴合。飞行甲板左右舷及艉缘使用 48 件 345 号格栅构成外伸安全网。网面微向外下折，靠机库的交界保留通行面。
- **黄色锚具**按 OBJ 更换三个圆帽绞盘及两个导链件，重排两路锚链和短引出段，沿现有艏甲板标高落座。

成品通过离线几何、接合、保存结构及件数检查。游戏内加载尚待验证。`Build.json`、`Verification.json`、`Structure.json` 和 `Installation.json` 记录变更、回读及安装哈希，`STATE.md` 保留续做信息。

复建需 Python 3.11+、NumPy、SciPy、Pillow 和 UnityPy，并可通过 `ALASKA_OBJ_ARCHIVE`、`NAVALART_DATA` 指定原始 OBJ ZIP 和本机游戏数据目录。先运行 `alaska_v3/prefab.py`、`alaska_faces/prefabs.py`、`alaska_v34/stock_v34.py`、`alaska_v35/stock_v35.py` 提取预制件，再运行 `alaska_v36/build_v36.py` 和 `alaska_v36/check_v36.py`。命令可用 `py -X utf8`。
