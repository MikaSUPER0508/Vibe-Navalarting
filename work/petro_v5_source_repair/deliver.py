from pathlib import Path
import json,hashlib,shutil,zipfile,datetime,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont

D=Path(__file__).parent;ROOT=D.parents[1]
R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'))
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
src=D/'candidate.na';sha=digest(src)
assert V['passed'] and R['sha256']==V['sha256']==sha
assert R['parts']<=3000 and R['budget_padding_parts']==0
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V4_Fair_Hull.na')
assert digest(live)==R['input_sha256'],'The marked input changed: rebase before installing.'
for mode in ['hull','layout']:
 assert json.loads((D/'previews'/f'{mode}_render.json').read_text('utf8'))['sha256']==sha

backup=ROOT/'outputs'/'checkpoints'/('Petro_V5_before_'+R['input_sha256'][:8]);backup.mkdir(parents=True,exist_ok=True)
before=backup/live.name
if before.exists():assert digest(before)==R['input_sha256']
else:shutil.copy2(D/'input.na',before)
stern_backup=backup/'Approved_stern_snapshot.na'
if stern_backup.exists():assert digest(stern_backup)==R['approved_stern_sha256']
else:shutil.copy2(D/'approved_stern.na',stern_backup)

O=ROOT/'outputs'/'Petropavlovsk_V5_Flat_Bow';O.mkdir(parents=True,exist_ok=True)
name='Petropavlovsk_V5_Flat_Bow.na';dest=O/name;save=live.with_name(name)
if save.exists() and digest(save)!=sha:
 save=save.with_name(save.stem+'_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(src,dest);shutil.copy2(dest,save)
assert digest(save)==digest(dest)==sha
assert len(E.parse(save).findall('./ship/part'))==R['parts']
assert digest(live)==R['input_sha256']

(O/'previews').mkdir(exist_ok=True)
for mode in ['hull','layout']:
 manifest=json.loads((D/'previews'/f'{mode}_render.json').read_text('utf8'))
 manifest['native701_normals']='Matches VertexEditHull: separate four-vertex sides, area-weighted normals within each side; no smoothing across separate parts.'
 (O/'previews'/f'{mode}_render.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
 for view in manifest['views']:shutil.copy2(D/'previews'/f'{mode}_{view}.png',O/'previews'/f'{mode}_{view}.png')
for n in ['build_report.json','validation.json','deck_reference.json','smoothing_report.json','input_audit.json']:shutil.copy2(D/n,O/n)

font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',27);small=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',22)
canvas=Image.new('RGB',(1920,1450),(31,40,49));draw=ImageDraw.Draw(canvas)
tiles=[('hull_bow_cheek.png','艏部：齐平侧舷、V3式平头，不制作尖端环'),('hull_anchor_center.png','锚坑：8件闭合船体，中央甲板1件'),('hull_red_side.png','中前侧舷：325→239件，减小大三角扭曲'),('hull_stern.png','船尾：保留已认可的520件，未再改形')]
for i,(filename,label) in enumerate(tiles):
 x=(i%2)*960;y=(i//2)*700
 im=Image.open(D/'previews'/filename).convert('RGB');im.thumbnail((950,640))
 canvas.paste(im,(x+(960-im.width)//2,y+50+(640-im.height)//2));draw.text((x+14,y+10),label,font=font,fill=(228,235,241))
draw.text((18,1410),f"V5：{R['parts']} / 3000件；甲板外沿舰体蓝，上表面独立涂色。离线预览，尚未游戏内验证。",font=small,fill=(205,217,226))
canvas.save(O/'V5修改预览.png')

readme=f'''# 彼得罗巴甫洛夫斯克 V5

游戏中打开：**{save.stem}**
总件数：**{R['parts']} / 3000**。按最后的“不要浪费件数”要求，不为凑满上限增加切片。

## 本次修改

- 船艏以V3为基础：挡板和侧舷齐平，取消凸出的挡板与尖端环，使用V3式平头。保留原有平直的上侧舷外缘，不把它收削掉。
- 锚坑简化成8个完整左右对称船体实体，两侧保留凹入、中央有实心船芯，不做左右贯通的孔。中央木甲板主体仍为1件，肩部少量实体补齐轮廓。省略小孔、卷边和装饰细节。
- 中前侧舷改用较稀疏的横纵六面体网格，从325件减到{R['mid_front_hull_parts']}件；曲率变化处作局部调整，减小长三角拉伸的阴影。两端衔接处允许少量斜向面。
- 按原OBJ检查139个绿色标记及附近的连续区域。普通船体保留源轮廓；中前平滑区域相对原OBJ抽样最大距离约{V['smoothed_patch_maximum_source_distance_m']*100:.1f}厘米。锚坑及其接边按简化要求调整，抽样最大差异约{max(V['anchor_boundary_fit_maximum_source_distance_m'],V['anchor_reference_maximum_distance_m'])*100:.1f}厘米，不以复原小细节为目标。
- 你已认可的船尾520件，从认可时的快照逐字段原样保留，包括位置、顶点、颜色和零件编号；本轮不再修改船尾。相邻船体接缝另行核对。
- 原存档中其余870件逐字段保留，其中推进轴、轴壳与支架384件。已侧移的上层建筑、0号炮座和三座模组炮塔均保留，没有恢复你已删除的零件。
- 保留五层水平水线过渡色；甲板外沿与舰体统一蓝色 #687C88，不增加白色或灰色侧舷勾边。单层木甲板上表面使用独立 #675B4A 和原生Wooden材质，可在 Single main deck 编组中选择、改色。

件数构成：船体{R['hull_parts']}，木甲板{R['wooden_deck_parts']}，蓝色甲板外沿{R['blue_perimeter_parts']}，其余保留{R['protected_parts']}，合计{R['parts']}。

## 核验与预览

最终存档重新读取后，通过件数、分组、保留字段、对称、正体积、实体折叠、连续外轮廓覆盖、船尾交接、五层分色及甲板重叠检查。轮廓和甲板重叠的余量仅为浮点接缝误差；详细数值见 validation.json。

预览从最终.na实际顶点生成，并按原生701每侧四顶点重算法线，不跨零件平滑。三座模组炮塔的网格未显示在离线预览中，但存档字段完整保留。木甲板预览使用纯色，游戏内仍保留原生木质材质。上层建筑保持你原有的侧移编辑位置，见layout_editing_layout.png。

**尚未进行V5游戏内加载、航行和光照检查。**

原带绿色标记的V4没有覆盖，已另外备份。

安装存档：{save}
带标记V4备份：{before}
认可船尾快照：{stern_backup}
最终SHA256：{sha}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(dest),installed_file=str(save),sha256=sha,parts=R['parts'],hull_parts=R['hull_parts'],wooden_deck_parts=R['wooden_deck_parts'],blue_perimeter_parts=R['blue_perimeter_parts'],protected_parts_unchanged=870,propulsion_parts_unchanged=384,approved_stern_parts_unchanged=520,mid_front_parts_before=325,mid_front_parts_after=R['mid_front_hull_parts'],anchor_recess_parts=8,anchor_centre_parts=1,marked_V4_backup=str(before),approved_stern_backup=str(stern_backup),installed_hash_verified=True,game_runtime_test=False)
for p in [O/'manifest.json',D/'delivery.json']:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read(O.name+'/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# V5完成
交付：{dest}
安装：{save}
SHA256：{sha}
件数{R['parts']}，不凑数。中前325→{R['mid_front_hull_parts']}，锚坑8，中央甲板1。
艏板齐平、V3平头，不做尖端环。外沿蓝色、独立木甲板。
认可船尾520逐字段一致，原推进384及其余保留870逐字段一致。
输入带绿标V4未覆盖，SHA={R['input_sha256']}。备份{before}。
完整输入快照input.na，认可船尾approved_stern.na及approved_stern_parts.json不要覆盖。
validation通过；实际XML预览匹配最终SHA。未进行游戏内加载验证。
下一次除非用户明确要求，不修改船尾。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
