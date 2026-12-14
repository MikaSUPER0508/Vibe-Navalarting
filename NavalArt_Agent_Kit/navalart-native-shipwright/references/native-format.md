# 原生 XML 与实际几何

## 保存结构和保留范围

`.na` 是 XML，直接船体零件在 `root/ship/part`。常见结构是 `part` 的类型 `id` 和唯一 `instanceId`，下面为 `data` 或 `vertexData`、`position`、`rotation`、`scale`、`color`、`armor`。用 `encoding='utf-8'` 写 XML；`utf8` 声明在某些解析器配合中文属性时会失败。

编辑时深复制未涉及的整个 part，保留未知属性、子节点、顺序及有效文本。尤其保留 `ignorePhysics`、`mirroredPartId`、`customPartId`、`isCustomPart`、`modname`、`customPart`、炮塔设置和负 scale。已知几何解析器不支持某个 id，不代表该件无效。不要拿只懂 0/701 的导出器重建所有旧零件。

`partGroups/group` 常以 `name/hotkey/primary/ids` 存储编组。允许同一件出现在多个组，也可能有未编组件；不要要求分区。合并/删除后维护所有成员引用和 primary。新 id 只须唯一，不必顺序连续。该项目所用编辑器有 0–9 热键共十组，其他版本先核实。

物理是否忽略由原 XML 控制。几何模型、碰撞与浮力、实际推进和操舵是不同能力；不擅自重置原存档物理，也不把原生几何件当功能设备。`color` 可有 6/8 位 hex、gloss、deckType，保留未知字段。木甲板常用 `deckType='Wooden'`，基础色预览不能验证游戏内纹理。

## 0 号可调节船体

本工程核对过的本地 `AdjustableHull` 网格法：前后各 24 点环，沿局部 Z 轴，前端 `+length/2`，后端 `-length/2`。采用实际网格规律，不把其一概视为方盒/圆柱。

这些规律来自本地已核对版本；遇游戏版本/保存格式改变，先用已知简单件及本地实现检验解码器，不能把旧脚本预览当作新版游戏效果的证明。

角点 i=0..23：`u=sin(i*pi/12), w=cos(i*pi/12)`。第一/第四象限采用 upCurve，第二/第三象限采用 downCurve；轴向边界点保持原值。令 `m=max(abs(u),abs(w))`：

```text
u' = u/m*(1-c) + u*c
w' = w/m*(1-c) + w*c
x  = u'*width/2 + (w'+1)/2 * spread/2 * u'
y_back  = w'*height/2
y_front = clamp(w'*height/2*heightScale + heightOffset*height,
                -height/2, height/2)
```

width/spread 按前后分别取 frontWidth/frontSpread 或 backWidth/backSpread。Curve=0 是方形边界，Curve=1 是圆/椭圆，介于其间是两者插值。前端 y 有**截断**：想当然地增加 heightOffset/heightScale 会削平顶缘，必须重建实际截面检查。

圆杆：`height=frontWidth=backWidth=直径`，spreads=0，curves=1，heightScale=1，heightOffset=0。圆锥台：将较大半径放后端，`height=2*r_back, backWidth=2*r_back, frontWidth=2*r_front, heightScale=r_front/r_back`。反向增长则交换两端并反向朝向。只改 width 不改 heightScale 会产生椭圆小端。

椭圆支撑可把宽度作为沿轴弦长、height 作为板厚，并旋转到目标支撑面。规则围板可用 Curve=0 的整块梯形实体；用 spread 表达上下宽度差。以共享截面参数构造各段，不分别拟合后靠重叠补缝。弯曲或带缺口轮廓按真实形状节点分段，不按每个 OBJ 三角形建件。

## 701 八顶点船体

`vertexData` 顺序：`a,b,c,d,i,ii,iii,iv`，每点有 x/y/z；`position` 是中心，rotation/scale 仍参与世界变换。`sym='None'` 可避免生成意外实体镜像，但不修改旧件的 sym。

实际三角面索引（按上述 0..7 顺序）：

```text
0,1,2   2,1,3   5,4,6   6,7,5
1,7,3   7,1,5   4,0,6   6,0,2
1,0,5   5,0,4   7,2,3   7,6,2
```

使用 `scripts/native_geometry.py` 中的 F。不是所有八顶点集合都能按任意排列形成正确原生实体。非共面四边形的**对角线**属于外观的一部分；改排序或自动反转布局可能换对角线并改变表面。不要只验证八顶点凸包，更不能把不合法的实际 F 自动替换成凸包后宣称修好。

本地 `VertexEditHull.UpdateMeshGeometry` 为每侧保留四个独立顶点，共24个；RecalculateNormals只在该侧两三角形之间共享面积加权法线，不跨六侧、也不跨零件光顺。`native701_sides` 提供该分组，预览默认 `--normal-mode native701`，可用 `--normal-mode flat` 诊断原始三角面。0号预览不在此声明复现游戏完整法线/材质。负scale下的世界法线还须考虑变换手性。

## 原生 251 缆绳

新建或返工的吊索、拉索和天线线缆用原版 `id="251"`。以同一存档或本地游戏版本里的 251 样件为模板，从已对齐几何或原件实际端面取两个世界坐标挂点，按米写入 `rope`。雷暴 V47 用两端中点定位、朝向由端点差计算，使用单位缩放，并为该批零件设置 `sides="12"`。以下是示例端点和直径。

```xml
<rope startX="0" startY="4" startZ="5"
      endX="2" endY="4.5" endZ="6" diameter="0.04" sides="12" />
```

替换原位线缆时按实际实例关系保留编组和适用属性。移动、镜像或安装组合件时，从新挂点重算世界端点。写回后核对 251 类型、两端、直径和挂点距离，参考 [V47 逐件回读](project/OUTPUT/Grozovoi_V47/Verification.json)。锚链仍使用原版链节。

## 变换、精度与工具

局部点先 scale，后 Unity ZXY 欧拉旋转，后 position：`R = Ry(y) @ Rx(x) @ Rz(z)`。角度为度。离线 Blender 视图采用 `(x,-z,y)`，不要把这个显示变换写回存档。

五位精度的操作顺序：共用世界坐标/截面 → 选中心与方向 → 量化 XML → **读回实际 XML** → 检查接合、体积及轮廓。只量化新增或授权修改的几何。两段 0 号的中心/角度分别量化后可能有几十微米差异，需按尺寸与可见性判断，不能以一个抽象阈值代替目视。

当本次用户**没有固定小数位要求**时，可以采用单精度往返表示来消除不同pivot重建的接点偏差：选择稳定二进制网格pivot，对共享坐标共同求解，使 `float32(local)+float32(position)` 在参与件上相同，再用float32的9有效数字往返表示（`.9g`）。9有效数字不是9位小数。也要保持相近但确实不同的薄层节点，不因强制统一到粗网格把它们合并。此模式可显式选择审计 `--no-precision-check`，范围、计数、有限值和编组检查仍然生效；不能用它规避用户明确要求的五位限制。

`native_geometry.mesh(part)` 返回 0/701 世界坐标和实际面；其他类型返回 None，调用方须记录并保留它们。`make_round_hull` 生成圆杆/锥台，`make_vertex_hull` 要求调用者给定正确 F 排列且正体积，不会偷偷换对角线。`ray_hits` 可查支架到壳体的接触，但单根中心射线不足以证明整个根截面嵌入。
