# 阿拉斯加 V3.1 · 发射器布置

以游戏存档目录中的 V3 为底稿。附件截图用于判读两种外形，`vehicle#usn_cgn_alaska_2` 用于确定四座管式发射器的两舷基座中心。

- 1 号区用四座原版 249，舰桥前高甲板左右各两座。旧有两座移位并增装两座，底脚随实际甲板坡度贴合。轴心依据 OBJ 基座组件 86–89。
- 2 号区在两舷低甲板各做一只发射箱。每只共六件，包括复用的 701 底座、一件 0 号箱体和四块 0 号顶盖。箱体长约 7.1 米，尺寸按截图轮廓及低甲板空间近似。顶盖关闭物理计算。
- 总件数 1,499。回读核对四座 249 的底脚、箱底及箱盖接触和全部 701 的 ABCD 朝向。发射箱为造型。游戏内加载和武器运行待验证。

`input.na` 为 V3 底稿快照，`Reference.png` 为用户标注的截图，`Build.json` 与 `Verification.json` 保留逐件信息。

## 复现

将 `ALASKA_OBJ_ARCHIVE` 指到源 OBJ 压缩包，将 `NAVALART_DATA` 指到本机的游戏数据目录。使用 Python、NumPy、SciPy、Pillow 和 UnityPy。

```text
python -X utf8 alaska_v3/prefab.py
python -X utf8 alaska_v3_launchers/refit.py
python -X utf8 alaska_v3_launchers/check.py
```
