MESSAGES = {
'app_title':('NavalArt 原生结构工具 1.1','NavalArt Native Structure Tool 1.1'),
'title':('原生结构工具','Native Structure Tool'),
'subtitle':('圆环 · 倾斜挡板 · 圆杆 · 围板 · 组件缩放','Rings · Leaning bulwarks · Rods · Walls · Scaling'),
'help':('使用说明','Instructions'), 'language':('语言','Language'),
'ring_tab':('圆环 / 挡板','Ring / Bulwark'), 'rod_tab':('端点圆杆','Rods'),
'wall_tab':('底板围板','Perimeter'), 'scale_tab':('组件缩放','Scale XML'),
'part_mode':('零件模式','Part mode'),
'mixed':('混合：0号本体 + 701挡板','Mixed: 0 body + 701 lip'),
'all0':('全部 0 号','All type 0'), 'all701':('全部 701','All type 701'),
'outer_radius':('外半径','Outside radius'), 'thickness':('向内厚度','Inward thickness'),
'body_height':('本体高度','Body height'), 'segments':('圆周分段','Circle segments'),
'radius_reference':('半径基准','Radius reference'),
'radius_max':('整个结构的最大外半径','Maximum radius of assembly'),
'radius_body':('圆环本体的外半径','Outside radius of ring body'),
'lip_direction':('上沿挡板','Upper bulwark'), 'outside':('外倾','Outward'), 'inside':('内倾','Inward'),
'upright':('直立上沿','Upright'), 'none':('不生成上沿','No upper lip'),
'lip_height':('挡板高度','Bulwark height'), 'tilt':('相对竖直倾角','Tilt from vertical'),
'start_angle':('起始方位角','Start angle'), 'sample_ref':('应用素材2式外倾预设','Apply reference-2 wedge preset'),
'ring_note':('厚度由外缘朝圆心收取。0号用楔形件拼接，701用八顶点直接构造；三维与剖面会同步更新。','Thickness is measured inward from the outer edge. Type 0 uses wedges; 701 uses eight vertices. Both previews update together.'),
'rod_note':('每行一组 x, y, z，按顺序连接。0号圆杆每段1件；701圆杆按多边形分块，件数较多。','Enter one x, y, z point per line. Consecutive points are connected. Type 0 uses one part per rod; 701 uses multiple solid sectors.'),
'radius':('圆杆半径','Rod radius'), 'rod_sides':('701 圆杆分边','701 rod sides'),
'load_locator':('从存档提取 Locator 点','Read Locator points from XML'),
'locator_note':('按颜色分组、装甲值排序；不同颜色不会跨组连线。','Groups by color and sorts by armor; different colors remain separate.'),
'wall_length':('底板长度','Base length'), 'front_width':('前端外宽','Front outside width'),
'back_width':('后端外宽','Back outside width'), 'wall_height':('围板高度','Wall height'),
'wall_note':('按矩形或对称梯形生成闭合围板，内边界整体内缩并做斜接；中间保持开口。','Closed walls follow a rectangle or symmetric trapezoid. The inner boundary is offset inward with mitered corners; the center stays open.'),
'choose_file':('选择 .na / .napart','Choose .na / .napart'), 'no_file':('尚未选择文件','No file selected'),
'factor':('等比例倍率','Uniform scale'), 'pivot':('缩放中心','Scale pivot'),
'save_scaled':('导出缩放副本','Export scaled copy'),
'scale_note':('保留零件、编组及未知属性。701缩放顶点，0号缩放尺寸；其他原生件保留并缩放，预览仅显示0/701。','Preserves parts, groups and unknown attributes. Scales 701 vertices and type-0 dimensions. Other types are preserved and scaled; only 0/701 are previewed.'),
'material':('外观与物理','Appearance & physics'), 'body_color':('本体 / 圆杆颜色','Body / rod color'),
'lip_color':('挡板颜色','Bulwark color'), 'armor':('装甲值','Armor'),
'physics':('参与物理（碰撞 / 浮力）','Participate in physics (collision / buoyancy)'),
'origin':('结构底部中心（圆环 / 围板）','Bottom center (ring / perimeter)'),
'refresh':('更新预览','Update preview'), 'export_na':('导出船舶 .na','Export ship .na'),
'export_zip':('导出组件 ZIP','Export component ZIP'), 'append':('追加到存档副本','Append to a ship copy'),
'initial_status':('填写参数即可开始。支持 + - * /、pi、sin/cos/tan（角度为度）。','Enter parameters to begin. Supports + - * /, pi and sin/cos/tan in degrees.'),
'preview':('结构预览','Structure preview'), 'three_d':('三维','3D'), 'top':('俯视','Top'), 'front':('正视','Front'),
'render_preview':('启用预览渲染','Render preview'),
'preview_paused':('预览渲染已关闭\n参数计算与导出仍可使用','Preview rendering is off\nParameter calculation and export remain available'),
'section_paused':('剖面预览已关闭','Section preview is off'),
'edges':('边线','Edges'), 'preview_help':('拖动旋转 · 滚轮缩放 · 预览来自实际零件几何','Drag to rotate · Wheel to zoom · Actual part geometry'),
'preview_empty':('填写参数即可预览结构','Enter parameters to preview'),
'counts':('0号 {zero} 件   ·   701 {vertex} 件','Type 0: {zero}   ·   701: {vertex}'),
'dimensions':('实际尺寸  {dims} m','Actual size  {dims} m'),
'section':('径向剖面  ·  左侧朝向圆心','Radial section · Center is to the left'),
'section_fallback':('预览可旋转；尺寸以导出的零件边界为准。','Rotate the preview; dimensions follow actual exported part bounds.'),
'section_dims':('外 → 内：厚度 {t} m\n下口外 / 内：{rb} / {ri}\n上口外 / 内：{rt} / {rti}\n倾角：{tilt}°（相对竖直）','Inward thickness: {t} m\nBottom outside / inside: {rb} / {ri}\nTop outside / inside: {rt} / {rti}\nTilt: {tilt}° from vertical'),
'section_note':('外半径按多边形最外顶点计；厚度向圆心收取。','Radius is measured at outer polygon vertices; thickness runs inward.'),
'valid_status':('{title}  |  共 {count} 件：0号 {zero}，701 {vertex}  |  尺寸 {dims} m','{title}  |  {count} parts: type 0 {zero}, 701 {vertex}  |  Size {dims} m'),
'ring_status':('下口 {rb}/{ri} m；上口 {rt}/{rti} m（外/内）。','Bottom {rb}/{ri} m; top {rt}/{rti} m (outside/inside).'),
'invalid_status':('参数无效：{error}','Invalid parameters: {error}'),
'saved':('已导出','Exported'), 'saved_message':('文件已保存：\n{path}','Saved to:\n{path}'),
'error':('无法完成操作','Could not complete operation'),
'save_ship':('保存新的船舶文件','Save a new ship file'), 'save_component':('保存自定义组件 ZIP','Save custom-part ZIP'),
'select_ship':('选择要追加的船舶存档','Choose the ship to append to'),
'save_copy':('保存追加后的船舶副本','Save the appended ship as a copy'),
'copy_required':('请选择新的文件名，保留原文件。','Choose a new file name to preserve the source.'),
'append_saved':('已保存副本，新增 {count} 件。{group}\n{path}','Saved a copy with {count} new parts. {group}\n{path}'),
'group_added':('已为新增件创建编组。','A group was added for the new parts.'),
'group_full':('原有编组已满；新增件未加入旧组。','Existing groups are full; new parts were left ungrouped.'),
'use_scale_export':('请使用“导出缩放副本”保留文件原有结构。','Use Export scaled copy to retain the original document structure.'),
'choose_scale_first':('请先选择需要缩放的文件。','Choose a file to scale first.'),
'unknown_preview':('另有 {count} 件其他类型零件，已保留但不参与预览。','{count} other parts are preserved but not previewed.'),
'locator_found':('提取到 {groups} 组、{points} 个定位点。','Read {points} locator points in {groups} groups.'),
'no_locator':('没有找到至少一组包含两个点的 Locator。','No Locator color group contains at least two points.'),
'region_ring':('圆环本体','Ring body'), 'region_lip':('倾斜挡板','Leaning bulwark'),
'region_rod':('圆杆','Rod'), 'region_wall':('底板围板','Perimeter wall'),
'model_out':('外倾圆环','Outward ring'), 'model_in':('内倾圆环','Inward ring'),
'model_up':('直立圆环','Upright ring'), 'model_ring':('圆环','Ring'),
'model_rods':('端点圆杆','Endpoint rods'), 'model_walls':('梯形底板围板','Trapezoid perimeter'),
'model_scale':('缩放组件','Scaled component'),
}

MESSAGES.update({
'outer_radius':('外半径 / 半长轴 a','Outer radius / major a'),
'shape':('轮廓参数','Outline parameters'), 'circle':('圆形（外半径）','Circle (outside radius)'),
'ellipse_axes':('椭圆：长短半轴','Ellipse: a + b'), 'ellipse_e':('椭圆：半长轴 + 离心率','Ellipse: a + e'),
'minor_axis':('半短轴 b','Minor semiaxis b'), 'eccentricity':('离心率 e','Eccentricity e'),
'major_direction':('长轴方向','Major-axis direction'), 'major_z':('沿 Z 轴','Along Z'), 'major_x':('沿 X 轴','Along X'),
'ellipse_preset':('应用素材3式椭圆预设','Apply reference-3 ellipse preset'),
'export_variants':('一同导出外倾 / 内倾两版','Export outward / inward versions'),
'variant_folder':('选择两版结构的导出目录','Choose a folder for both versions'),
'ellipse_status':('a={a} m，b={b} m，e={e}；椭圆厚度按外边界法线向内收取。','a={a} m, b={b} m, e={e}; ellipse thickness is offset inward normal to the boundary.'),
'template_tab':('基准件','Template'), 'choose_template':('导入基准 .na / .napart','Import template .na / .napart'),
'template_piece':('基准零件','Template part'), 'all_parts':('全部零件','All parts'),
'template_method':('生成方式','Generation method'), 'template_fit':('闭合贴合（生成701）','Closed sweep (outputs 701)'),
'template_copy':('保形复制（保留0/701）','Rigid array (retains 0/701)'),
'template_axis':('基准件切向','Template tangent'), 'auto_axis':('自动识别','Automatic'),
'x_axis':('X 方向','X direction'), 'z_axis':('Z 方向','Z direction'),
'template_note':('闭合贴合会统一两端截面并按曲率调整段宽；保形复制保持形状，间隙或重叠取决于间距。可从多件组件中选择单件作基准。','Closed sweep matches end profiles and adapts each span to curvature. Rigid array preserves shape; gaps/overlaps depend on spacing. Select one part from a multi-part source when needed.'),
'template_missing':('请先导入基准件。','Import a template first.'),
'template_status':('基准 {source} 件 × {copies} 段；路径 a={a}，b={b}，e={e}。','{source} template parts × {copies} segments; path a={a}, b={b}, e={e}.'),
'model_ellipse_out':('外倾椭圆','Outward ellipse'), 'model_ellipse_in':('内倾椭圆','Inward ellipse'),
'model_ellipse':('椭圆围板','Ellipse walls'), 'model_template_fit':('基准件闭合围板','Closed template sweep'),
'model_template_copy':('基准件保形阵列','Rigid template array'),
})

HELP_ZH = '''NavalArt 原生结构工具 1.1 — 使用说明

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
'''

HELP_EN = '''NavalArt Native Structure Tool 1.1 — Instructions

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
'''

ERRORS = {
'圆环段数须为 3 到 720 的整数':'Circle segments must be an integer between 3 and 720.',
'须满足外半径 > 厚度 > 0，本体高度 > 0，挡板高度 ≥ 0':'Require outside radius > thickness > 0, body height > 0, and lip height >= 0.',
'挡板相对竖直方向的倾角须小于 80°':'The absolute tilt from vertical must be less than 80 degrees.',
'内侧半径不足；减小厚度、倾角或挡板高度，或增大外半径':'The inner radius is too small. Reduce thickness, tilt or lip height, or increase the outside radius.',
'相邻端点重合或太近':'Consecutive endpoints coincide or are too close.',
'每行填写三个坐标，例如：0, 1, 2':'Enter three coordinates per line, for example: 0, 1, 2.',
'杆件须有 2 到 500 个点':'Rods need between 2 and 500 points.',
'701 圆杆分边数须为 8 到 96 的偶数':'701 rod sides must be an even integer between 8 and 96.',
'围板厚度超过底板可用尺寸':'Wall thickness exceeds the available base dimensions.',
'围板尺寸须为正数':'All wall dimensions must be positive.',
'颜色须为六位或八位十六进制色值':'Use six or eight hexadecimal color digits.',
'装甲值无效':'Invalid armor value.', '数值或算式无效':'Invalid number or arithmetic expression.',
'仅支持数字、四则运算、pi 和 sin/cos/tan/sqrt/atan/abs；角度使用度。':'Use numbers, arithmetic, pi and sin/cos/tan/sqrt/atan/abs only; angles are in degrees.',
'组件名称无效':'Invalid component name.', '缩放倍率须在 0.00001 到 10000 之间':'Scale must be between 0.00001 and 10000.',
'文件不是受支持的 .na 或 .napart XML':'This file is not a supported .na or .napart XML document.',
}


class Translator:
    def __init__(self,lang='zh'): self.lang=lang
    def __call__(self,key,**values): return MESSAGES.get(key,(key,key))[self.lang=='en'].format(**values)
    def help(self): return HELP_EN if self.lang=='en' else HELP_ZH
    def model_title(self,title):
        key={'外倾圆环':'model_out','内倾圆环':'model_in','直立圆环':'model_up','圆环':'model_ring','端点圆杆':'model_rods','梯形底板围板':'model_walls','缩放组件':'model_scale','外倾椭圆':'model_ellipse_out','内倾椭圆':'model_ellipse_in','椭圆围板':'model_ellipse','基准件闭合围板':'model_template_fit','基准件保形阵列':'model_template_copy'}.get(title)
        return self(key) if key else title
    def error(self,error):
        s=str(error)
        if self.lang=='zh': return s
        if s in ERRORS: return ERRORS[s]
        if any('\u3400'<=ch<='\u9fff' for ch in s): return 'Check the dimensions and numeric inputs; the requested geometry is invalid.'
        return s


ERRORS.update({
'半长轴须为正数':'The major semiaxis must be positive.',
'离心率须满足 0 ≤ e < 1':'Eccentricity must satisfy 0 <= e < 1.',
'须满足半长轴 a ≥ 半短轴 b > 0':'Require major semiaxis a >= minor semiaxis b > 0.',
'椭圆分段数须为 8 到 720 的整数':'Ellipse segments must be an integer between 8 and 720.',
'倾斜椭圆挡板请使用混合或701模式；全0号支持直立椭圆':'Use Mixed or 701 for leaning ellipse lips. All-type-0 mode supports upright ellipses.',
'椭圆内偏移已交叉；请减小厚度、倾角或挡板高度':'The inward ellipse offset crosses itself. Reduce thickness, tilt or lip height.',
'贴合模式支持平直0号和701；曲面0号请使用保形阵列':'Closed sweep supports flat type 0 and 701; use Rigid array for curved type-0 parts.',
'贴合模式需要贯穿整段的基准截面；请选择单个零件或使用保形阵列':'Closed sweep needs a template spanning the full segment. Select a single part or use Rigid array.',
'基准件目前支持0号和701；其他类型请先单独保存为原生组件':'Templates currently support type 0 and 701. Save those parts as a separate native component first.',
})
HELP_ZH += '''
椭圆参数与素材3
可直接输入半长轴a、半短轴b，或输入a和离心率e。b = a × sqrt(1 − e²)，e须在0到1之间。长轴可沿X或Z，旋转角仍可调整。素材3式预设约为a=4.465501、b=3.319507、e=0.668884，30段。
“一同导出外倾/内倾两版”按当前尺寸和倾角绝对值生成两版，分别包含.na和带缩略图的自定义组件ZIP，并建立新的结果文件夹。
椭圆外边界使用椭圆上的分段点，厚度按各外板法线向内偏移并求交，保持角部连接。它的径向厚度随位置略有变化；这是椭圆与圆形半径差定义的区别。倾斜上缘为等距偏移轮廓，按竖直倾角向外或向内延伸。
混合模式的椭圆本体使用0号楔形，倾斜上沿使用701。全701件数更少；全0号支持直立椭圆，倾斜椭圆上沿须选择混合或701。

基准件输入
在“基准件”页导入.na/.napart。多零件文件可选择某一件，或选择全部。自动切向按首件较长的水平轴判断，可手动指定X/Z。
“闭合贴合”把基准件两端配成公共截面，再根据圆/椭圆相邻接缝生成701。适合贯穿整段的围板、倾斜截面；保留原颜色、装甲和物理属性。0号仅平直/楔形可作此类截面，圆杆等曲面请使用保形复制。
“保形复制”逐件平移和旋转原0/701，不改变其形状。此模式不保证自动闭合，间距不足可重叠，间距过大可留缝；请查看预览。
'''
HELP_EN += '''
Ellipse parameters and reference 3
Enter major semiaxis a and minor semiaxis b, or a and eccentricity e. b = a * sqrt(1 - e²), with 0 <= e < 1. The major axis may follow X or Z. The reference-3 preset is approximately a=4.465501, b=3.319507, e=0.668884, with 30 sectors.
Export outward / inward versions generates both variants from the current dimensions and absolute tilt angle, with .na and thumbnail-equipped component ZIP files in a new result folder.
Outside vertices lie on the specified ellipse. Thickness is offset inward normal to each outer panel, with intersected mitered corners. Radial thickness therefore varies slightly around an ellipse. Leaning top edges follow constant-offset contours, outward or inward at the specified tilt from vertical.
Mixed ellipse mode uses type-0 body wedges and a 701 leaning lip. All-701 uses fewer parts. All-type-0 supports upright ellipses; choose Mixed or 701 for a leaning ellipse lip.

User templates
Import .na/.napart in the Template tab. Select one part or the full component. Automatic tangent uses the first piece's longer horizontal axis; X or Z can be selected manually.
Closed sweep matches the two ends into a common profile and builds 701 pieces between circle/ellipse seams. It suits wall strips and leaning profiles, retaining source color, armor and physics. Only flat/wedge type-0 profiles can be swept this way; curved type 0, such as rods, should use Rigid array.
Rigid array translates and rotates the original 0/701 parts without deforming them. It does not guarantee closure: spacing may create gaps or overlaps. Inspect the preview.
'''
