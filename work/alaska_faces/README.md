# 阿拉斯加 V3.2

从含用户自定义发射箱和红色标记的 V3.1 继续。成品 1,723 件，按存档零件记录计数，包括自定义零件封装和其 53 个子件。

- 左舷发射箱沿船长对正，六个底脚同高，原自定义箱盖沿用开启姿态。新底座按 OBJ 的 Mk143 底座控制边取平面轮廓，下沿逐段贴合实档低甲板，上沿为水平面。箱底标高 Y=7.784799 米。库内原始自定义资产作为底稿保留。
- 278、282 试配时背座在斜面转折处露边。正式版使用两件 306，按红标外立面的斜面法线落座。四件 279 分别装在舰桥顶和后部平台的圆形基座上。
- 本轮补建舰桥窗带与眉沿、机库艉观察室、上层门及把手、两舷吊架、雷达座围环和桅顶环箍。上层建筑几何依据为 `vehicle#usn_cgn_alaska_2`。外观薄片已标记关闭物理计算。

游戏存档和实际 XML 几何已离线回读。发射箱支脚和新增基座接合、雷达面朝向及 701 朝艏检查通过。游戏内加载与雷达功能待验证。

## 恢复与复现

`input.na` 是 V3.1 精确底稿，`radar_samples.na` 是有 278、282 样件的参考存档。`launcher_source.napart` 是原自定义资产副本。

使用 Python、NumPy、SciPy、Pillow 和 UnityPy。设置 `ALASKA_OBJ_ARCHIVE` 指向原 OBJ 压缩包，`NAVALART_DATA` 指向本机游戏数据目录。预制件网格由本机游戏读取。

```text
python -X utf8 alaska_v3/prefab.py
python -X utf8 alaska_faces/prefabs.py
python -X utf8 alaska_faces/build_stage.py
python -X utf8 alaska_faces/check_stage.py
```
