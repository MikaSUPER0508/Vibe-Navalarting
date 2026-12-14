from pathlib import Path
import json,hashlib,shutil,zipfile,datetime
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).parent;ROOT=D.parents[1];R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'));src=D/'candidate.na';sha=hashlib.sha256(src.read_bytes()).hexdigest()
assert V['passed'] and V['parts']==3000 and R['sha256']==V['sha256']==sha
live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves\Petropavlovsk_V2_3000.na')
assert hashlib.sha256(live.read_bytes()).hexdigest()==R['input_sha256'],'Current V2 changed; preserve edits and rebase first'
O=ROOT/'outputs'/'Petropavlovsk_V3_OBJ_Hull';O.mkdir(parents=True,exist_ok=True);name='Petropavlovsk_V3_OBJ_Hull.na';dest=O/name;shutil.copy2(src,dest);save=live.with_name(name)
if save.exists() and hashlib.sha256(save.read_bytes()).hexdigest()!=sha:save=save.with_name(save.stem+'_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(dest,save);assert hashlib.sha256(save.read_bytes()).hexdigest()==sha
(O/'previews').mkdir(exist_ok=True)
for p in (D/'previews').glob('*'):
 if p.suffix in ['.png','.json']:shutil.copy2(p,O/'previews'/p.name)
for mode in ['hull','layout']:
 proof=json.loads((O/'previews'/f'{mode}_render.json').read_text('utf8'));assert proof['sha256']==sha
for n in ['build_report.json','validation.json','deck_reference.json']:shutil.copy2(D/n,O/n)
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',30);small=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',23)
can=Image.new('RGB',(1800,1340),(32,41,50));draw=ImageDraw.Draw(can)
for y,filename,title in [(55,'hull_bow_cheek.png','V3 船艏 · 原 OBJ 三角面走势与平直外缘'),(710,'hull_stern.png','V3 船尾 · 原轮廓与斜向接缝')]:
 im=Image.open(D/'previews'/filename).convert('RGB');im.thumbnail((1800,595));can.paste(im,((1800-im.width)//2,y));draw.text((24,y-44),title,font=font,fill=(228,235,241))
draw.text((24,1300),'3000 件；五层水线过渡；单层木甲板及齐平金属边。离线预览，尚未游戏内验证。',font=small,fill=(203,214,222));can.save(O/'艏艉修改预览.png')
readme=f'''# 彼得罗巴甫洛夫斯克 V3

游戏中选择：**{save.stem}**
总件数：**3000 / 3000**。

- 水上侧舷按照原 OBJ 的三角面、折线和艏部平直外缘制作。相邻三角面沿原对角线合为一个闭合 701 实体；未配对三角面也使用一个完整左右贯通的顶点编辑实体，不额外拆成三小块。
- 艏艉改为随原面走势的斜向接合。船壳从 V2 的 1520 件减为 **{R['hull_parts']} 件**，删除了旧版艏部无用密集直切段，重做了船尾。
- 修正上一版两个船尾折叠实体。新船体和甲板的实际游戏浮点坐标重读后，未检出实体折叠。
- 金属勾边直接构成船体顶部的外表面，与单层木甲板共享接合面。勾边按甲板平面轮廓内缩约 0.4 m、埋入约 0.3 m，并包覆艏艉端部，不再使用穿过船壳的独立外贴条。
- 保留贴图确定的五层水平水线过渡色。锚坑采用 OBJ 外侧形状和实体内芯，不贯通左右舷。
- 推进轴、轴壳和支架 **384 件**保持 V2 原样。你移动的上层建筑、三个模组炮塔及其他未涉及零件共 **{R['protected_parts']} 件**逐字段保持一致。
- 甲板为一层原生 Wooden 木面；其余预算用于长甲板面的可编辑分段，没有叠加甲板或隐藏占数零件。

本版船壳 {R['hull_parts']} 件、木甲板 {R['wooden_deck_parts']} 件、金属边 {R['metal_perimeter_parts']} 件，保留部分 {R['protected_parts']} 件，合计 3000。

## 核验范围

实际 .na 重新读取后检查了总件数、分组、保留字段、左右对称、五层分色、重复实体和实体折叠。对船壳及勾边外表面的三角面内部和边缘附近进行了三维采样，采样点到原 OBJ 有界三角面的最大距离约 {V['bounded_source_maximum_distance_m']*1000:.4f} mm。此数值只描述已检查的外表面采样，不代表全部面、材质或游戏物理测试。

预览由最终 .na 生成；三座模组炮塔的网格未在离线预览中显示，但存档字段完整保留。木面离线显示纯色，游戏内仍使用原生 Wooden 材质。上层建筑仍保留你侧移后的编辑位置，见 layout_editing_layout.png。

**本版尚未进行游戏内加载和航行验证。** 之前版本、Save1 和当前游戏编辑会话均未覆盖。

游戏存档：{save}
最终 SHA256：{sha}
输入 V2 SHA256：{R['input_sha256']}
原始 OBJ SHA256：{R['source_geometry_sha256']}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(dest),installed_file=str(save),sha256=sha,parts=3000,hull_parts=R['hull_parts'],wooden_deck_parts=R['wooden_deck_parts'],metal_perimeter_parts=R['metal_perimeter_parts'],protected_parts=870,propulsion_parts_unchanged=384,installed_hash_verified=True,game_runtime_test=False)
for p in [O/'manifest.json',D/'delivery.json']:p.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read(O.name+'/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# V3 完成
交付：{dest}
安装：{save}
SHA256：{sha}
输入：原 V2，未检测到后续手工修改；870 件原字段保护。
3000 总件数，船壳 {R['hull_parts']}，木甲板 {R['wooden_deck_parts']}，金属边 {R['metal_perimeter_parts']}。
推进结构384原样保留，侧移上层和3座模组炮塔保留。
正X源侧面求可见包络，按原OBJ面及对角线制作。斜向原边缘保留；不再用恒Z零宽裁切。
所有新件以闭合701实体完成，原三角面第四角沿旧边增加中点，避免原先每三角面分3小块。浮点误差下易折叠的极窄源碎面不保留。
顶端.3m源皮肤直接划分木芯及金属边，平面内缩.4m且艏艉包覆，无外贴穿模。
源三维有界三角面距离作为权威检查；X射线包络在锚坑悬边和水平面不唯一，因此仅留作诊断，不作为表面距离通过条件。
真实XML重新读回浮点，无新件折叠；几何/外表面采样离线通过。游戏内未验证。
render.py 生成 hull 与 layout，均匹配最终SHA。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
