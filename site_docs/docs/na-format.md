# NavalArt `.na` 存档格式契约

面向需要解析 / 生成 / 验收 `.na` 的 Agent。内容均来自本仓库脚本（`audit_na.py`、
`native_geometry.py`、`demo_701.py`）与自带样例，未在别处证实的一律标注「待核实」。

## 最小结构与样例

```xml
<?xml version='1.0' encoding='utf-8'?>
<root>
  <ship>
    <part id="0" instanceId="2">
      <data length="1" height="1" frontWidth="1" backWidth="1" />
      <position x="0" y="0" z="0" />
      <rotation x="0" y="0" z="0" />
      <scale x="1" y="1" z="1" />
    </part>
    <partGroups>
      <group name="sample" hotkey="1" primary="2" ids="2" />
    </partGroups>
  </ship>
</root>
```

可运行样例：`samples/minimal.na`（单件 0 号）、`samples/seam701.na`（两件 701 共享截面）。

## 层级与必需字段

| 路径 | 说明 |
|---|---|
| `root` | 根元素，`audit_na.load_bytes` 只接受 `root`/`ship` 结构 |
| `root/ship` | 船体容器；所有零件为它的直接子元素 `part` |
| `root/ship/part` | 一个零件实例；**每件必须有整数 `instanceId`**，且不得重复 |
| `root/ship/partGroups/group` | 编组；`ids` 为逗号分隔的 `instanceId` 列表 |

`part` 的 `id` 属性是构件类型（原版编号，如 `0`、`701`、`1669`）；缺 `id` 会被审计记为
错误。`instanceId` 是存档内唯一实例号，与 `id` 无关，且**最大值不等于件数**。

## 三类主力构件

### 0 号 · 可调船体

网格由存档参数生成，因此尺寸列在构件索引中留空（`null`，不是 0）。

| 属性 | 含义 |
|---|---|
| `data/@length` | 局部 Z 向长度 |
| `data/@height` | 高度 |
| `data/@frontWidth` / `backWidth` | 前后端宽度 |
| `data/@heightOffset` / `heightScale` | 前端高度截断与比例（建模手册提到，改后需回读网格） |
| 曲率 | `0` 为方截面，`1` 为圆/椭圆截面；圆端按 24 点环 |

`data` 各属性必须是有限数值（`audit_na.numeric_fields` 用 `Decimal` 解析并检查 `is_finite`）。

### 701 号 · 顶点编辑船体

```xml
<part id="701" instanceId="1">
  <vertexData ax=.. ay=.. az=.. bx=.. by=.. bz=.. cx=.. cy=.. cz=.. dx=.. dy=.. dz=..
              ix=.. iy=.. iz=.. iix=.. iiy=.. iiz=.. iiix=.. iiiy=.. iiiz=..
              ivx=.. ivy=.. ivz=.. sym="None" />
  <position .../><rotation .../><scale .../><color .../><armor .../>
</part>
```

- 16 个坐标：`a/b/c/d`（前向面）与 `i/ii/iii/iv`（对侧面）。原生顶点顺序即
  `a,b,c,d,i,ii,iii,iv`。
- **上下约定（默认 `+Y` 方向）**：701 件放置时，**AB 与 I、II 点默认在 `+Y` 方向**（A、B 在上，C、D 在下；I、II 在上，III、IV 在下）。`make_vertex_hull` 默认开启 `require_y_up=True` 强制拦截颠倒；`navalart verify` 同时按 `vertexData` 本地 y 坐标（`ordering_701`）与世界坐标（`inversion_701`）校验。
- **左右约定**：A、C 在 `+X` 侧，B、D 在 `-X` 侧（I、III 在 `+X`，II、IV 在 `-X`）。
  左右对调会让面绕序反转、签名体积为负；`verify` 会判失败。
- **硬性要求：ABCD 面朝前**。装船件以当前存档舰艏为前，独立组合件以导出约定的前向为前。
- **吸附容差统一 `0.001 m`**：按世界坐标逐顶点比三维距离，超限按接缝另行修整。
- 顶点数据参与精度检查（`audit_na.geometry_values` 会检查 `vertexData` 数值）。

### 1669 号 · 自由船体

- 实例特性写在 `advancedHullDesign` 内，观测到的 `formatVersion=5`，含独立的
  `shape`、`edit`、`appearance`、`collision`、`armor` 数据段。
- **样例与构造器**：`samples/freeform1669.na` 是从真实存档提取的实例；`navalart loft OBJ OUT --mode 1669`
  可由截面生成 1669。二者只做过离线结构审计，**未在游戏内加载验证**。
- payload 实测约定：`世界坐标 = modelPosition × axisScale`（`position/rotation/scale` 再作用其上）。

## 通用子元素

| 元素 | 属性 | 说明 |
|---|---|---|
| `position` | `x` `y` `z` | 平移 |
| `rotation` | `x` `y` `z` | Unity ZXY 欧拉角 |
| `scale` | `x` `y` `z` | 缩放；负值用于镜像，法线与碰撞需一并核对 |
| `color` | `hex`、`gloss` | 颜色与光泽；少量 `hex` 含 `!` 后缀需原样保留 |
| `armor` | `value` | 装甲值（毫米）；与几何厚度是两回事 |

世界坐标由局部点依次做缩放、ZXY 旋转、平移得到；需要实际网格时用
`navalart.geometry().mesh(part)`，不要手算。

## 编组与其他属性

- `group` 属性：`name`、`hotkey`、`primary`、`ids`。`ids` 含不存在的成员会被审计判错；
  `primary` 不在成员表内只记警告；跨组共享件由 `cross_group_shared_parts` 统计。
- `part` 可选属性（审计会读取或保留）：
  - `modname`：模组件命名空间；未知模组数据会被保留，不会被当成可舍入的几何数据。
  - `ignorePhysics`：`"true"` 表示关闭物理（纯涂装薄片必须关闭并回读确认）。
  - `mirroredPartId` / `customPartId`：指向其他实例的引用；悬空引用只记警告，不自动修复。
  - `<customPart ...>`：自定义件数据；`<turret>` 等其余子元素的文本与属性在往返中必须保留。

## 编码与命名

- 文件为 UTF-8 XML；**允许但不强制 BOM**。读 CSV 请用 `utf-8-sig`（仓库里 24 个 CSV 带 BOM）。
- 扩展名 `.na` 是整船 / 组合件存档；`.napart` 为独立部件，其与 `.na` 的差异在本仓库
  尚未闭环验证——**待核实**。
- 存档本身是文本，但含大量浮点，提交前用 `navalart compare` 而不是手工 diff 判断改动。

## 验收判据（硬门槛）

1. 一锤定音：`navalart verify FILE`（或目录批量）的 `passed` 为 `true`——
   它包含结构审计、701 朝向/体积/上下/世界倒置、件数上限。
2. 701 件 ABCD 朝前、AB 在上/CD 在下（A/C 为 +X，B/D 为 -X），逐件从**最终文件**回读确认。
3. 701 跨件吸附：`verify --check-seams`（容差 0.001 m，近邻带 0.005 m）无未吸附接缝。
4. 纯涂装薄片：`verify --check-livery` 确认 `ignorePhysics="true"`；承重件沿用自身物理属性。
5. 缆线：`verify --check-cables` 筛查细长 0/701 件（应改用 251 号）；锚链仍用原版链节件（未自动校验）。
6. 写回现场存档只走 `navalart publish`，且必须提供开工时记录的 `--expected-sha256`。

所有报告都带 `game_runtime_test: false`：离线结论不等于游戏内实测。
