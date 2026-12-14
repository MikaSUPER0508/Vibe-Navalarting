from pathlib import Path
import json,hashlib,shutil,zipfile,datetime,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).parent;ROOT=D.parents[1];R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'));A=json.loads((D/'propulsion_audit.json').read_text('utf8'));src=D/'candidate.na';sha=hashlib.sha256(src.read_bytes()).hexdigest();assert sha==V['sha256']==A['sha256'] and V['passed'] and V['parts']==3000
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V1_Hull.na');assert hashlib.sha256(live.read_bytes()).hexdigest()==R['input_sha256'],'Live V1 changed; rebase before delivery'
O=ROOT/'outputs'/'Petropavlovsk_V2_3000';O.mkdir(parents=True,exist_ok=True);name='Petropavlovsk_V2_3000.na';dest=O/name;shutil.copy2(src,dest)
save=live.with_name(name)
if save.exists() and hashlib.sha256(save.read_bytes()).hexdigest()!=sha:save=save.with_name('Petropavlovsk_V2_3000_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(dest,save);assert hashlib.sha256(save.read_bytes()).hexdigest()==sha
(O/'previews').mkdir(exist_ok=True)
for p in (D/'previews').glob('*'):
 if p.name.startswith('before_'):continue
 if p.suffix in ['.png','.json']:shutil.copy2(p,O/'previews'/p.name)
for mode in ['hull','propulsion','layout']:
 proof=json.loads((O/'previews'/f'{mode}_render.json').read_text('utf8'));assert proof['sha256']==sha
for n in ['build_report.json','validation.json','propulsion_audit.json','deck_reference.json']:shutil.copy2(D/n,O/n)
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',28)
can=Image.new('RGB',(1800,1400),(29,36,44));draw=ImageDraw.Draw(can)
source=ROOT/'work'/'petro_20261114'/'previews'/'propulsion_source_side.png';generated=D/'previews'/'propulsion_side.png'
for y,p,label in [(46,source,'OBJ 推进结构参考'),(744,generated,'V2 推进轴、轴壳与支架 · 合计 384 件')]:
 im=Image.open(p).convert('RGB');im=im.resize((1800,650));can.paste(im,(0,y));draw.text((24,y-38),label,font=font,fill=(225,232,237))
can.save(O/'推进结构对照.png')
readme=f'''# 彼得罗巴甫洛夫斯克 V2 · 3000 件

主文件：{name}
游戏中查找：{save.stem}
总件数：**3000 / 3000**。其中原生 701 为 {V['part_types']['701']} 件，0 号为 {V['part_types']['0']} 件，原有模组炮塔为 3 件。

## 本版修改
- 从你当前游戏内实际保存的 {R['input_parts']} 件版本继续，保留侧移的上层建筑、已增加的三座炮塔及其他未涉及的手工编辑。
- 船体曲面增加有效分段，船壳 **{R['hull_parts']} 件**，采用完整左右贯通的顶点编辑实体；水平/垂直分段共用边界坐标。
- 最新红框中的水上船艏大三角平面已重做：改为弧形横剖面，向舷侧平顺过渡，保持艏尖锐利、甲板轮廓连续。
- 水线沿用贴图侧视图估计的 Y≈+0.65 m，保留 5 层水平过渡色。两侧锚坑仍有各自内壁与实体船芯。
- 主甲板使用 **{R['wooden_deck_parts']} 件单层木面**，原生 `deckType=Wooden`，颜色 #675B4A。
- 沿甲板外沿及锚坑边缘铺设 **{R['metal_perimeter_parts']} 件金属勾边**，颜色 #838383，内缩宽度约 0.40 m，下沿埋入船体约 0.30 m。木面与金属上表面齐平，不额外铺设甲板装饰。
- 根据你解除 40 件限制的决定，推进轴、轴壳与支架合计 **{R['propulsion_parts']} 件**。12 件原有圆轴及后轴套保留，前轴壳、支架按 OBJ 的实际外形、倾角、倒角重新构造为闭合 701 实体，保留原始外表面，向内封闭 15 mm。

## 核验
- 实际 .na 重读确认正好 3000 件，所有新件体积为正、数值有效、编组不超过 10 个。
- {V['protected_parts_unchanged']} 个保留零件的所有字段逐项保持一致，包含三个原有模组炮塔。
- {V['float32_longitudinal_hull_joins']} 处纵向接缝、{V['float32_horizontal_hull_joins']} 处水平接缝通过实际游戏浮点坐标一致性检查。
- {V['flush_wood_to_metal_joins']} 个木面/金属勾边接点通过齐平核验；{V['perimeter_lip_samples']} 个勾边下沿采样检查通过，下沿最大向外偏差小于 0.01 mm。
- 推进结构源模型的顶点和三角面中心采样到重建表面的最大偏差小于 0.01 mm；外形对照见“推进结构对照.png”。这个数字用于外表面重建核对，不代表游戏内物理测试。
- 预览全部从最终 .na 生成。**尚未进行本版游戏内加载与航行测试。**

## 预览说明
`hull_*` 为本轮修改的船体、甲板及推进结构预览；上层建筑保留你原来的侧移编辑位置，见 `layout_editing_layout.png`。炮塔的模组网格不在离线预览中显示，存档中的三座炮塔字段均已保留，继续使用你原有的 weapon collection.namod。
木质表面的离线预览为纯色，游戏内使用原生 Wooden 甲板材质。

## 文件位置
游戏存档：{save}
原有 V1、Save1 均保留。
本轮输入 SHA256：{R['input_sha256']}
最终 V2 SHA256：{sha}
原始 OBJ SHA256：{R['source_geometry_sha256']}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(dest),installed_file=str(save),sha256=sha,parts=3000,hull_parts=R['hull_parts'],shaft_and_support_parts=R['propulsion_parts'],wooden_deck_parts=R['wooden_deck_parts'],metal_perimeter_parts=R['metal_perimeter_parts'],current_user_edits_preserved=True,installation_hash_verified=True,game_runtime_test=False)
for p in [O/'manifest.json',D/'delivery.json']:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read(O.name+'/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# V2 3000 件完成
输出：{dest}
游戏存档：{save}
SHA256：{sha}
预算正好3000，船壳{R['hull_parts']}，木面{R['wooden_deck_parts']}，勾边{R['metal_perimeter_parts']}，推进轴/轴壳/支架{R['propulsion_parts']}。
用户已明确解除旧40件推进结构上限。仍用单层主甲板，金属边内缩.4m、下埋.3m。用户最新红框水上艏部大三角平面已重做为弧形过渡；艏尖、甲板边缘连续。
本轮从游戏真实input.na（1893件）开始。保护498个未涉及原件，保留上层X+47.02644侧移和3个35616模组炮塔；用户输入已删除的舵件不恢复。V1和Save1不覆盖。
几何基准仍是原始OBJ，比例1，不套旧项目15倍。
入口build.py（加载V1只读几何定义，执行最终 source_surface_rebuild）。前面的包络研究未作为交付推进几何使用；最终按原表面拼成闭合701、向内封15mm，外形核对通过。
nativefloat使用9有效数字往返表示，二进制共享坐标解，无需强行五位小数。
验证validation.json，推进结构源对照propulsion_audit.json，预览由实际最终XML生成并绑定SHA。
尚未游戏内加载验证。渲染前移除PYTHONPATH，建模Python3.12使用旧项目pylibs。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
