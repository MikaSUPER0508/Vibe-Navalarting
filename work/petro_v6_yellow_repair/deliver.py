from pathlib import Path
import json,hashlib,shutil,zipfile,datetime,collections,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).parent;ROOT=D.parents[1]
R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'));P=json.loads((D/'parts.json').read_text('utf8'))
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
sha=digest(D/'candidate.na');assert R['sha256']==V['sha256']==sha and V['passed'] and not V['micro_z_panels']
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V5_Flat_Bow.na')
assert digest(live)==R['input_sha256'],'Marked V5 changed: inspect before installing.'
for mode in ['hull','layout']:assert json.loads((D/'previews'/f'{mode}_render.json').read_text('utf8'))['sha256']==sha
backup=ROOT/'outputs'/'checkpoints'/('Petro_V6_before_'+R['input_sha256'][:8]);backup.mkdir(parents=True,exist_ok=True);before=backup/live.name
if before.exists():assert digest(before)==R['input_sha256']
else:shutil.copy2(D/'input.na',before)
O=ROOT/'outputs'/'Petropavlovsk_V6_Flush_Hull';O.mkdir(parents=True,exist_ok=True);name=O.name+'.na';dest=O/name;save=live.with_name(name)
if save.exists() and digest(save)!=sha:save=save.with_name(save.stem+'_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(D/'candidate.na',dest);shutil.copy2(dest,save)
assert digest(dest)==digest(save)==sha and len(E.parse(save).findall('./ship/part'))==R['parts'] and digest(live)==R['input_sha256']
(O/'previews').mkdir(exist_ok=True)
for mode in ['hull','layout']:
 manifest=json.loads((D/'previews'/f'{mode}_render.json').read_text('utf8'));manifest['native701_normals']='Separate four-vertex sides; smooth normals only within each native side. No smoothing between separate parts.'
 (O/'previews'/f'{mode}_render.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
 for view in manifest['views']:shutil.copy2(D/'previews'/f'{mode}_{view}.png',O/'previews'/f'{mode}_{view}.png')
for n in ['build_report.json','validation.json','smoothing_report.json','input_audit.json']:shutil.copy2(D/n,O/n)
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',27);small=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',22)
canvas=Image.new('RGB',(1920,1450),(31,40,49));draw=ImageDraw.Draw(canvas)
tiles=[('hull_bow.png','船艏：外缘齐平，恢复锚洞开口，闭合水下艏柱'),('hull_fore_side.png','前侧舷：短面段，修复横向突出和长接缝'),('hull_underwater_close.png','水下：横纵实体分段，减少细长三角面'),('hull_tip_close.png','船尖：圆滑收尖，保留窄平头，不制作尖端环')]
for i,(filename,label) in enumerate(tiles):
 x=i%2*960;y=i//2*700;im=Image.open(D/'previews'/filename).convert('RGB');im.thumbnail((950,640));canvas.paste(im,(x+(960-im.width)//2,y+50+(640-im.height)//2));draw.text((x+14,y+10),label,font=font,fill=(228,235,241))
draw.text((18,1410),f"V6：{R['parts']} / 3000件；船尾、推进结构及上层建筑保留。离线预览，尚未游戏内加载验证。",font=small,fill=(205,217,226));canvas.save(O/'V6修改预览.png')
zones=collections.Counter(p.get('zone','deck') for p in P)
readme=f'''# 彼得罗巴甫洛夫斯克 V6

游戏中打开：**{save.stem}**
总件数：**{R['parts']} / 3000**。不为凑满上限增加零件。

## 本版修改

- 对照实际存档的21个黄色标记处理。合并中前部原约3—6厘米的密集碎段，重做艏尖不足3厘米的连续小块；新生成零件中没有纵向不足10厘米的小段。
- 水上中前侧舷的主要纵向控制间隔由约3米缩至约1.5米，并延伸处理前方侧舷的长三角面。保留必要的轮廓转折，使用完整左右对称701实体。
- 水下主体改用横纵六面体网格；艏柱用连续斜向曲面收口，减少把垂直网格裁成尖细三角条的情况。水线下缘与现有分色面真实衔接，原有五层分色保留。
- 图1标出的水下艏柱缺口、侧面长接缝以及图2异常横向突出均已修复，并从最终存档重新生成近景检查。
- 按最后一张图重做锚洞前方外缘：与前段连续、齐平，每个面段共面，不再出现原先的斜三角过渡和向外凸出的楔形边。
- 锚洞恢复V5原有开口控制点和4.5米的纵向范围；中央顶部半宽约{V['anchor_opening_minimum_halfbeam_m']:.3f}米，没有沿用处理中缩小的开口。内部采用简化凹面，左右不贯通；中央木甲板主体仍为1件。
- 船尖以少量有效站位圆滑收尖，保留窄平头，取消尖端环及突出的挡板。甲板外沿保持舰体蓝色 #687C88；上表面仍为独立 #675B4A 和原生Wooden材质。
- 已认可船尾520件，按当前存档逐字段保留。本版没有改动船尾、原有384件推进轴及支架、上层建筑位置、0号炮座和三座模组炮塔。带黄色标记的V5未覆盖。

## 验证范围

最终存档重新读取，通过零件数、分组、对称、正体积、实体折叠、保留字段、甲板覆盖与重叠、船体轮廓覆盖检查。截图所示的缺口和横向突出在最终近景中消失。详细数值见validation.json。

外缘各面段的两三角法线最大夹角约{V['flush_edge_maximum_quad_warp_degrees']:.6f}度，表示该外缘已共面。它不是整条船的光滑程度指标。曲面仍由有限数量的原生零件近似，水下轮廓和锚坑内部作了简化。

所有预览匹配最终存档SHA256；701按游戏每侧四顶点的规则计算法线，没有跨零件强制平滑。木甲板在离线预览中使用纯色，游戏内仍保留Wooden材质。三座模组炮塔网格未在预览中显示，存档字段完整保留。上层建筑保持原先侧移的编辑位置，见layout_editing_layout.png。

**尚未进行V6游戏内加载、航行和光照验证。**

安装存档：{save}
带黄色标记V5备份：{before}
SHA256：{sha}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(dest),installed_file=str(save),sha256=sha,parts=R['parts'],yellow_marks_rebuilt=21,protected_parts_unchanged=870,propulsion_parts_unchanged=384,approved_stern_parts_unchanged=520,anchor_opening_minimum_halfbeam_m=V['anchor_opening_minimum_halfbeam_m'],anchor_central_deck_parts=1,centimetre_fragment_panels_in_new_geometry=0,flat_rim_parts=zones['flush_rim'],underwater_body_parts=zones['under_grid']+zones['under_stem']+zones['under_top_join'],marked_V5_backup=str(before),installed_hash_verified=True,game_runtime_test=False)
for p in [O/'manifest.json',D/'delivery.json']:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read(O.name+'/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# V6完成
交付：{dest}
安装：{save}
SHA256：{sha}
2978件；黄标21已重做，新生成件无纵向小于0.1米碎段；横纵水下主体+连续斜向艏柱，修复横向突出和缺口。
水上主站距3→1.5米，Z72..102.5前侧舷也重做。
用户最后要求：锚洞不要缩小，恢复V5开口；外缘和前段平齐，不要斜三角过渡。已完成。锚坑中央木甲板1件，开口顶端半宽约1.485米。
船尾520保留当前输入字段。原推进384及全部870原保留件不变。原带黄色V5没有覆盖；备份{before}。
validation通过；hull/layout预览与最终SHA相同；未进行游戏内加载。
原临时PNG缓存移至D:/GPT/2026-11-14/Navalart_preview_cache，交付outputs内的预览保持原位。V6 work/previews是指向D盘缓存的Junction。
C盘满时build.py曾写入失败，已从本聊天工具记录完整恢复，恢复副本D:/GPT/2026-11-14/Navalart_preview_cache/recovered_build.py；当前build.py包含后续最终修改。
本机默认pwsh路径失效，后续exec_command使用C:/Windows/System32/WindowsPowerShell/v1.0/powershell.exe并login=False；Python运行时仍在。
后续除非用户明确要求，不修改船尾。不要覆盖本版输入快照input.na。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
