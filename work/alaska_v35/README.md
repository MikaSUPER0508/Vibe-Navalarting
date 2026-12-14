# 阿拉斯加 V3.5

以 NavalArt 中玩家手改后的 V3.4 为起点，底稿 2105 件，成品正好 2500 件。原生 `.na` 位于 `alaska_v35/Alaska_Hull_V3.5.na`，`input.na` 保留起始存档。

- 四块红标机库甲板 1339、1341、1343、1345 各厚 0.05 米。移除重复铺板，将各自下方的四个原生支承实体延伸到原铺面顶高，逐站核验与相邻板的共边。机库两舷外缘的筏架位置保留为手调区域，涵盖源件 183 和 60–65 以及对舷对应位置。
- 桅杆优先补了两层检修格栅、三段直梯、护栏、平台支撑、信号旗和信号索具。信号旗依据 OBJ 色块做近似。OBJ 的 SPS‑49、SPS‑55 和导航雷达在本机未找到对应原版整件，三处留空。现有原版雷达随底稿保留。
- 其余新增件按 OBJ 布置，包括 43 个飞行甲板系留环、16 处灯、四艘小艇及吊索、系泊件、锚链、通风格栅、水密门和原版栏杆。栏杆柱脚按折阶后的甲板标高定位，绕开各段系泊件和甲板落差。
- 来源为 ×68.81 的 OBJ 主壳 `_2` 及独立细节网格和贴图，`trans_1` 未参与。新增 399 件均可在游戏内独立编辑。离线模型、接缝、保留区和结构检查已完成，游戏内加载尚未检查。

`Build.json`、`Verification.json`、`Structure.json` 和 `Installation.json` 记录参考来源、变更、检查及安装哈希。

如需复建，请准备 Python 3.11+ 和 NumPy、SciPy、Pillow、UnityPy。将 `ALASKA_OBJ_ARCHIVE` 设为原 `阿拉斯加.zip` 的路径，或把原压缩包放在用户 Downloads。将 `NAVALART_DATA` 指向本地游戏的 `NavalArt_Data`。解包后依次运行 `alaska_v3/prefab.py`、`alaska_faces/prefabs.py`、`alaska_v34/stock_v34.py`、`alaska_v35/stock_v35.py`、`alaska_v35/build_v35.py` 和 `alaska_v35/check_v35.py`。源网格使用者可用 `py -X utf8` 运行这些脚本。
