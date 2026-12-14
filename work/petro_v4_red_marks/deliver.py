from pathlib import Path
import json,hashlib,shutil,zipfile,datetime,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).parent;ROOT=D.parents[1];R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'));Q=json.loads((D/'quality_audit.json').read_text('utf8'));src=D/'candidate.na';sha=hashlib.sha256(src.read_bytes()).hexdigest()
assert V['passed'] and Q['passed'] and R['sha256']==V['sha256']==Q['sha256']==sha
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V3_OBJ_Hull.na');assert hashlib.sha256(live.read_bytes()).hexdigest()==R['input_sha256'],'Marked V3 changed; rebase before delivery'
backup=ROOT/'outputs'/'checkpoints'/('Petro_V4_before_'+R['input_sha256'][:8]);backup.mkdir(parents=True,exist_ok=True);before=backup/live.name
if before.exists():assert hashlib.sha256(before.read_bytes()).hexdigest()==R['input_sha256']
else:shutil.copy2(D/'input.na',before)
O=ROOT/'outputs'/'Petropavlovsk_V4_Fair_Hull';O.mkdir(parents=True,exist_ok=True);name='Petropavlovsk_V4_Fair_Hull.na';dest=O/name;shutil.copy2(src,dest);save=live.with_name(name)
if save.exists() and hashlib.sha256(save.read_bytes()).hexdigest()!=sha:save=save.with_name(save.stem+'_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(dest,save);assert hashlib.sha256(save.read_bytes()).hexdigest()==sha and len(E.parse(save).findall('./ship/part'))==3000
(O/'previews').mkdir(exist_ok=True)
for p in (D/'previews').glob('*'):
 if p.suffix in ['.png','.json']:shutil.copy2(p,O/'previews'/p.name)
for mode in ['hull','layout']:
 p=json.loads((O/'previews'/f'{mode}_render.json').read_text('utf8'));assert p['sha256']==sha
for n in ['build_report.json','validation.json','quality_audit.json','deck_reference.json','input_audit.json']:shutil.copy2(D/n,O/n)
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',28);small=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',23)
canvas=Image.new('RGB',(1920,1450),(31,40,49));draw=ImageDraw.Draw(canvas)
tiles=[('hull_red_side.png','侧舷：横纵六面体分段，减小面片扭曲'),('hull_bow_cheek.png','船艏：参考 Save1 收口，柔化曲线'),('hull_green_deck.png','原绿色区域：32 块合为 1 块'),('hull_anchor_center.png','锚坑中央：1 块主体；外沿使用舰体蓝色')]
for i,(filename,label) in enumerate(tiles):
 x=(i%2)*960;y=(i//2)*700;im=Image.open(D/'previews'/filename).convert('RGB');im.thumbnail((950,645));canvas.paste(im,(x+(960-im.width)//2,y+48));draw.text((x+14,y+9),label,font=font,fill=(228,235,241))
draw.text((18,1410),'3000 件；独立木甲板颜色；原有推进结构及上层建筑保留。离线预览，尚未游戏内验证。',font=small,fill=(205,217,226));canvas.save(O/'V4修改预览.png')
readme=f'''# 彼得罗巴甫洛夫斯克 V4

游戏中打开：**{save.stem}**
总件数：**3000 / 3000**。

## 本版处理

- 根据你在实际存档中标出的 7 个红色、32 个绿色、7 个蓝色零件定位问题。红色侧舷改用横纵排列的完整左右贯通 701 六面体，缩小了长面跨度，并控制四个顶点不共面造成的斜向阴影。
- 原绿色甲板区域的 **32 件合为 1 件**。主木甲板全船从 V3 的 335 件降为 **{R['wooden_deck_parts']} 件**，不再使用密集薄片或上下叠层；接缝和外轮廓真实相接，不用补片覆盖。
- 锚坑中央为 **1 件主要木甲板实体**，两侧锚坑保留各自凹面与实体船芯，不贯通左右舷。两侧肩部根据轮廓另作少量实体。
- 蓝色过渡区域的甲板坡度和舷侧逐步衔接，去掉突然变坡的大折线。船艏参考 Save1 的高度错位收口方法，保留平直上沿，柔化水线上下的艏柱轮廓。Save1 未被修改。
- 依照你最后确认的颜色要求，**甲板外沿和侧舷统一使用舰体蓝色 #687C88**，没有独立白色/灰色勾边。木质上表面仍使用独立的 #675B4A 与原生 Wooden 材质，可在 `Single main deck` 编组中批量选择、改色。
- 船尾采用完整矩形网格实体，边界处按原轮廓裁切，避免把整个高度区域拉成很长的斜三角面。
- 保留五层水平水线过渡色。船体 {R['hull_parts']} 件，木甲板 {R['wooden_deck_parts']} 件，蓝色外沿 {R['blue_perimeter_parts']} 件，保留部分 {R['protected_parts']} 件，合计 3000。
- 原有推进轴、轴壳和支架 **384 件**逐字段保留；上层建筑的侧移位置、三座模组炮塔及其他未涉及的零件也保留。你标记过的 V3 原件和存档均未覆盖。

## 核验范围

最终 .na 重新读取后通过总件数、分组、保留字段、对称性、正体积、实体折叠、五层分色、甲板重叠及交接检查。甲板平面重叠面积为 0。红色侧舷区域最长纵向面段约 {Q['red_zone_maximum_longitudinal_panel_length_m']:.1f} m，实际网格中同一四角面两三角法线的最大夹角约 {Q['red_zone_maximum_quad_triangle_angle_degrees']:.2f}°；该指标用于检查面片扭曲，不能代替游戏内观察。

预览从最终 .na 生成。三座模组炮塔的网格未在离线预览中显示，存档字段保持完整；木甲板在预览中显示纯色，游戏内仍使用原生 Wooden 材质。上层建筑保持你已侧移的位置，见 layout_editing_layout.png。

**尚未进行本版游戏内加载和航行验证。**

游戏存档：{save}
带标记 V3 备份：{before}
最终 SHA256：{sha}
输入 V3 SHA256：{R['input_sha256']}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(dest),installed_file=str(save),sha256=sha,parts=3000,hull_parts=R['hull_parts'],wooden_deck_parts=R['wooden_deck_parts'],blue_perimeter_parts=R['blue_perimeter_parts'],protected_parts=870,propulsion_parts_unchanged=384,green_region_before=32,green_region_after=1,anchor_centre_parts=1,marked_V3_backup=str(before),installed_hash_verified=True,game_runtime_test=False)
for p in [O/'manifest.json',D/'delivery.json']:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read(O.name+'/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# V4 完成
交付：{dest}
安装：{save}
SHA256：{sha}
输入带标记V3：{R['input_sha256']}；红7、绿32、蓝7；仅5965还有实际顶点/位置手改，也在要求重做区域内。
870件保留字段逐项相同，推进384，3模组炮塔与侧移上层保留。V3未覆盖，备份{before}。
3000 总件数；船壳{R['hull_parts']}，木甲板{R['wooden_deck_parts']}，蓝外沿{R['blue_perimeter_parts']}。本次没有补件数的甲板切片。
用户最终颜色：外沿=舰体蓝687C88，上表面独立Wooden675B4A。
绿32变1；锚坑中央1主体。横纵封闭六面体为主。艏柱高度依从Save1收口拓扑，原参考未修改。
主侧舷源包络低/高控制线平滑后，四角面平面约束；原平直甲板外缘保留线性控制点，避免无用细分。艏部允许小幅宽度调整，改善阴影。
stern_rect用矩形YZ网格截取真实源投影轮廓，边界少量凸多边形闭合，避免斜u网格在艉部下弯处严重扭曲。
validation和quality_audit均通过；新实体无折叠，甲板无平面重叠，界面浮点误差小于0.01mm。预览匹配最终SHA。
未进行游戏内加载验证。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
