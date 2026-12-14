# 使用说明 / Instructions

NavalArt 原生结构工具 1.1

双击 NavalArt_Native_Toolkit.exe 启动，无需安装 Python。
右上角可切换中文 / English；“使用说明”中有完整帮助。
取消勾选预览上方“启用预览渲染”可暂停三维和剖面显示；参数与导出仍可使用。
拖动预览可旋转，滚轮缩放；圆环同时提供剖面。
参数变动后会自动更新。示例位于 Examples 文件夹。
内置“素材2式外倾预设”使用同类0号楔形构造。

椭圆可按a/b或a/e输入；“一同导出外倾/内倾两版”可批量输出。
“基准件”页可导入.na/.napart并选择闭合贴合或保形阵列。

Open NavalArt_Native_Toolkit.exe; no Python installation is needed.
Use the top-right language selector for Chinese / English and the Instructions button for full help.
Uncheck Render preview to pause the 3D and section previews; parameter calculation and export remain available.
Drag the preview to rotate and use the wheel to zoom. Rings also have a radial cross-section.
Parameters update the preview automatically. See Examples for sample exports.

本次已验证 / Verified
• 原生0/701实际网格、中心开口、体积、相邻分段接缝。
• .na编组、唯一编号和.napart实际尺寸/中心。
• 内置说明与中英切换，切换后保留参数。
• 打包后的EXE启动、界面和ZIP/PNG导出。
• Native meshes, open centers, volume, seams, groups, IDs and custom-part bounds.
• Bilingual help, parameter retention and the packaged executable.
游戏内加载尚未测试 / In-game loading has not been tested.

NavalArt 原生结构工具 1.1 — 使用说明

圆环与倾斜挡板
外半径按多边形最外顶点计算。内半径 = 外半径 − 向内厚度，厚度不会加到外侧。平面段中间的径向距离略小于顶点处；增加分段可以减小多边形近似误差。

半径基准可选择：
• 整体最大外半径：外倾时下口自动缩小，使整个结构的最外缘不超过输入半径。
• 圆环本体外半径：本体外缘固定，外倾上沿可以伸到更大的半径。

倾角从竖直方向计算。外倾时上口更大，内倾时上口更小。挡板的高度是竖直高度，厚度沿径向向内计算，不是斜面法向厚度。

零件模式
• 混合：圆环本体使用0号，挡板使用701。
• 全部701：每段本体或挡板使用一个八顶点零件。
• 全部0号：参考素材2的楔形做法，将倾斜剖面分成直角楔形。一般每段挡板需4件，特定坡度可减为2件；直立段每段1件。
0号与701均生成真实原生几何，保持中心开口。界面显示的件数包含全部内部原生零件。

可视化预览
取消勾选“启用预览渲染”可停止三维与剖面渲染，同时跳过预览面片准备，减少预览开销。关闭后仍可修改参数、切换语言和导出；再次勾选时会显示当前最新结构，并保留视角。组件ZIP导出仍会生成所需缩略图。
参数有效后自动更新三维视图和径向剖面。左键拖动旋转、滚轮缩放，按钮切换三维/俯视/正视。边线显示分段和三角面；剖面标示由外向内的厚度及上下口半径。预览与导出使用同一份实际零件数据。

端点圆杆
每行输入x, y, z，依次连接。0号每段1件；701圆杆按圆周分块，24边圆杆每段12件。方向计算使用atan2，包含竖直及反向端点。
可从旧Locator存档提取点，按颜色分组、装甲值排序；不同颜色不跨组连接。提取只读，不删除原定位件。

底板围板
输入矩形或对称梯形的外尺寸，按真实内缩边界构造四面闭合围板，保留中间开口，四角为斜接。混合模式在这里优先使用701；全部0号会分解成更多楔形件。

组件缩放
支持.na和.napart。默认以自定义组件记录的中心缩放；船舶默认以原点缩放，可修改中心。保留编组、材质、物理、未知属性和其他原生件；预览仅解码0与701。通过“导出缩放副本”保存完整文件。

导出与导入
“导出船舶.na”生成可编辑原生存档，分配唯一instanceId并写入编组。
“导出组件ZIP”包含同名文件夹、.napart和512×512透明PNG。解压同名文件夹到NavalArt的CustomParts目录后，在游戏内导入。尺寸和中心按实际零件边界计算。
“追加到存档副本”会保留原有部件、编组和未知字段，另存一个新文件。有空余热键组时会为新增件创建组；十组已满时保持原组不动。

常用设置
颜色可填六位或八位十六进制色值；装甲单位遵循游戏。参与物理默认关闭，适合装饰围板；按需要开启。几何杆件不会自动获得绳索受力、推进或操舵能力。
数值支持安全算式，如2/3、sqrt(2)、sin(30)、pi；三角函数输入角度为度。程序不执行输入文本中的脚本。

验证范围
工具按项目核对的0/701网格及Unity旋转规则生成，导出已进行离线几何、开口、接缝、体积和元数据检查。预览不复现游戏全部材质及物理效果；游戏内加载仍需实际验证。

椭圆参数与素材3
可直接输入半长轴a、半短轴b，或输入a和离心率e。b = a × sqrt(1 − e²)，e须在0到1之间。长轴可沿X或Z，旋转角仍可调整。素材3式预设约为a=4.465501、b=3.319507、e=0.668884，30段。
“一同导出外倾/内倾两版”按当前尺寸和倾角绝对值生成两版，分别包含.na和带缩略图的自定义组件ZIP，并建立新的结果文件夹。
椭圆外边界使用椭圆上的分段点，厚度按各外板法线向内偏移并求交，保持角部连接。它的径向厚度随位置略有变化；这是椭圆与圆形半径差定义的区别。倾斜上缘为等距偏移轮廓，按竖直倾角向外或向内延伸。
混合模式的椭圆本体使用0号楔形，倾斜上沿使用701。全701件数更少；全0号支持直立椭圆，倾斜椭圆上沿须选择混合或701。

基准件输入
在“基准件”页导入.na/.napart。多零件文件可选择某一件，或选择全部。自动切向按首件较长的水平轴判断，可手动指定X/Z。
“闭合贴合”把基准件两端配成公共截面，再根据圆/椭圆相邻接缝生成701。适合贯穿整段的围板、倾斜截面；保留原颜色、装甲和物理属性。0号仅平直/楔形可作此类截面，圆杆等曲面请使用保形复制。
“保形复制”逐件平移和旋转原0/701，不改变其形状。此模式不保证自动闭合，间距不足可重叠，间距过大可留缝；请查看预览。


=======================================================

NavalArt Native Structure Tool 1.1 — Instructions

Rings and leaning bulwarks
The outside radius is measured at the outermost polygon vertices. Inside radius = outside radius − inward thickness. Thickness is never added outside the specified edge. Mid-face radial distances are slightly smaller than at polygon vertices; more segments reduce this polygon approximation.

Radius reference:
• Maximum radius of assembly: an outward lip reduces the bottom radius so the entire structure stays within the specified maximum radius.
• Outside radius of ring body: fixes the body radius and allows an outward lip to extend farther.

Tilt is measured from vertical. Outward tilt increases the top radius; inward tilt decreases it. Bulwark height is vertical height. Its thickness is radial and measured inward, rather than normal to the sloping face.

Part modes
• Mixed: type 0 ring body with a type 701 bulwark.
• All 701: one eight-vertex part for each body or bulwark sector.
• All type 0: follows reference 2 by subdividing the leaning cross-section into right wedges. Usually four parts per leaning sector; special slopes need two. An upright sector needs one.
Both modes generate actual editable native geometry and preserve the center opening. Displayed counts include all native parts.

Visual preview
Uncheck Render preview to stop 3D and cross-section rendering and skip preview-polygon preparation. Parameters, language switching and export remain available. Re-enable it to display the latest model while retaining the view angle. Exporting a component ZIP still creates its required thumbnail.
Valid parameters update the 3D view and radial section automatically. Drag with the left mouse button to rotate, use the wheel to zoom, and switch between 3D, top and front views. Edges show part sectors and triangles. The section illustrates inward thickness and bottom/top radii. Preview and export share the same actual part data.

Endpoint rods
Enter one x, y, z point per line. Consecutive points are connected. Type 0 uses one part per rod; a 24-sided type 701 rod uses 12 solid parts. Direction uses atan2, including vertical and reversed endpoints.
You may read points from an existing Locator save. Points are grouped by color and sorted by armor. Groups remain separate. Reading does not delete locators from the source.

Perimeter walls
Enter outside dimensions for a rectangle or symmetric trapezoid. Four walls use an actual inward-offset boundary with mitered corners and an open center. Mixed mode uses 701 here; all-type-0 mode subdivides the walls into wedges.

Scaling XML
Supports .na and .napart. Custom parts default to their recorded center; ships default to the origin. The pivot is editable. Groups, materials, physics settings, unknown attributes and other native part types are retained. Only 0 and 701 are decoded for preview. Use Export scaled copy to preserve the full document.

Exporting
Export ship .na creates editable native parts with unique instance IDs and groups.
Export component ZIP contains a matching folder, .napart file and 512×512 transparent PNG. Extract the folder into NavalArt's CustomParts directory, then import it in the game. Size and center metadata use actual native mesh bounds.
Append to a ship copy preserves old parts, groups and unknown fields and saves a new file. It creates a group when a hotkey is free; if all ten groups are used, existing groups remain unchanged.

Other settings
Colors accept six or eight hexadecimal digits. Armor follows game units. Physics is disabled by default for decorative structures; enable it when needed. Geometry does not automatically provide rope tension, propulsion or steering.
Numeric inputs support safe expressions such as 2/3, sqrt(2), sin(30) and pi. Trigonometric functions use degrees. Input text is not executed as a script.

Validation scope
Generation follows the project's verified native 0/701 meshes and Unity rotation order. Offline checks cover geometry, openings, seams, volume and metadata. The preview does not reproduce all game materials or physics. In-game loading still requires an actual game test.

Ellipse parameters and reference 3
Enter major semiaxis a and minor semiaxis b, or a and eccentricity e. b = a * sqrt(1 - e²), with 0 <= e < 1. The major axis may follow X or Z. The reference-3 preset is approximately a=4.465501, b=3.319507, e=0.668884, with 30 sectors.
Export outward / inward versions generates both variants from the current dimensions and absolute tilt angle, with .na and thumbnail-equipped component ZIP files in a new result folder.
Outside vertices lie on the specified ellipse. Thickness is offset inward normal to each outer panel, with intersected mitered corners. Radial thickness therefore varies slightly around an ellipse. Leaning top edges follow constant-offset contours, outward or inward at the specified tilt from vertical.
Mixed ellipse mode uses type-0 body wedges and a 701 leaning lip. All-701 uses fewer parts. All-type-0 supports upright ellipses; choose Mixed or 701 for a leaning ellipse lip.

User templates
Import .na/.napart in the Template tab. Select one part or the full component. Automatic tangent uses the first piece's longer horizontal axis; X or Z can be selected manually.
Closed sweep matches the two ends into a common profile and builds 701 pieces between circle/ellipse seams. It suits wall strips and leaning profiles, retaining source color, armor and physics. Only flat/wedge type-0 profiles can be swept this way; curved type 0, such as rods, should use Rigid array.
Rigid array translates and rotates the original 0/701 parts without deforming them. It does not guarantee closure: spacing may create gaps or overlaps. Inspect the preview.
