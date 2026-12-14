from pathlib import Path
import json,hashlib,shutil,zipfile,datetime,xml.etree.ElementTree as E
from PIL import Image,ImageDraw,ImageFont
D=Path(__file__).parent;ROOT=D.parents[1];R=json.loads((D/'build_report.json').read_text('utf8'));V=json.loads((D/'validation.json').read_text('utf8'));assert V['passed'];source=D/'candidate.na';sha=hashlib.sha256(source.read_bytes()).hexdigest();assert sha==V['sha256']
O=ROOT/'outputs'/'Petropavlovsk_V1';O.mkdir(parents=True,exist_ok=True);name='Petropavlovsk_V1_Hull.na';output=O/name;shutil.copy2(source,output)
save=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves')/name
if save.exists() and hashlib.sha256(save.read_bytes()).hexdigest()!=sha:
 save=save.with_name('Petropavlovsk_V1_Hull_'+datetime.datetime.now().strftime('%H%M%S')+'.na')
shutil.copy2(output,save);assert hashlib.sha256(save.read_bytes()).hexdigest()==sha
for n in ['validation.json','build_report.json','propulsion_audit.json']:
 shutil.copy2(D/n,O/n)
(O/'previews').mkdir(exist_ok=True)
images=['generated_perspective','generated_side','generated_top','generated_bow','generated_bow_side','generated_stern','generated_superstructure','generated_bottom','generated_shaft_close','propulsion_source_side','propulsion_generated_side','propulsion_source_angle','propulsion_generated_angle']
for n in images:shutil.copy2(D/'previews'/f'{n}.png',O/'previews'/f'{n}.png')
renderproof=json.loads((D/'previews'/'generated_render.json').read_text('utf8'));assert renderproof['sha256']==sha;shutil.copy2(D/'previews'/'generated_render.json',O/'previews'/'generated_render.json')
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',30)
canvas=Image.new('RGB',(1800,1396),(29,36,44));draw=ImageDraw.Draw(canvas)
for row,(n,label) in enumerate([('propulsion_source_side','OBJ 推进结构参考'),('propulsion_generated_side','NavalArt 简化重建 · 双轴及支架合计 40 件')]):
 im=Image.open(O/'previews'/f'{n}.png').convert('RGB');canvas.paste(im,(0,48+row*698));draw.text((32,8+row*698),label,font=font,fill=(224,232,237))
canvas.save(O/'推进轴对照.png')
groups='\n'.join(f'- {k}：{v} 件' for k,v in R['groups'].items())
readme=f'''# 彼得罗巴甫洛夫斯克 V1

文件：{name}
总计 {V['parts']} 件（701 顶点编辑船体 {R['part_types']['701']} 件，0 号 {R['part_types']['0']} 件），上限 3000 件，余量 {V['spare_parts']} 件。

## 本版内容
- 以提供的彼得罗船体 OBJ 为几何基准，沿用已有米制尺寸，不再缩放。Z+ 为船头，Y 为高度，X 为左右舷。
- 船壳使用 701，按纵向站位和水平高度分段；可贯通左右的对称分段用一件完整实体完成。水下中段减少分层，船头、船尾加密。
- 船头参考 Save1 的尖艏顶点布局，重置水上艏线和甲板收尖，移除抬起的尖角。保留彼得罗原有整体尺寸，不照搬 Save1 的船形。
- 锚坑为两侧各自内凹的简化弧形，中间保留实体，不左右贯通。
- 主甲板仅铺一层；上层建筑保留主要舰桥、烟囱、平台、主桅，省去甲板栏杆、索具等装饰。
- 9 个炮座均使用 0 号：3 个中心线主炮座、6 个舷侧炮座。
- 两根推进轴、轴套、前轴壳和支架合计 **40 件**：圆轴及后轴套 12 件 0 号，前轴壳 16 件 701，独立斜撑 12 件 701。双舵及操舵结构另计 36 件。
- 推进轴保持源模型拟合轴线；轴套同轴，前轴壳按真实截面外包络重建。支架保留源位置、倾角和主要轮廓，细小倒角简化。推进结构原图与实际存档重建的同角度比较见“推进轴对照.png”。

## 水线涂色
按用户提供的带贴图侧视图估算，涂色中心在原 OBJ **Y≈+0.65 m**，图像估算精度约 ±0.15 m；不是按 OBJ 的 Y=0 直接套色。5 层横向过渡范围为 Y=-0.10 至 +1.40 m，每层 0.30 m，从防污漆棕色过渡到舷侧蓝灰色。
实际游戏中的浮态、排水量和水线高度尚未测试。

## 离线核验
- 实际 .na 重读，全部为原生 701/0 号，体积为正、数值有限，编组与零件编号有效。
- {V['full_beam_symmetric_parts_verified']} 个左右贯通实体通过对称检查。
- {V['float32_station_and_deck_interfaces_verified']} 处船壳/甲板站位接缝，以及 {V['float32_shaft_fairing_interfaces_verified']} 处前轴壳接缝通过游戏浮点坐标一致性检查。
- 5 层分色保持水平；锚坑射线检查确认两侧有独立内壁与实体船芯。
- 实际圆轴和轴套中心对拟合轴线的最大偏差小于 0.01 mm。
- 预览由最终 .na 生成。支架与舵为保留主要轮廓的简化实体，未声称与全部 OBJ 三角面完全相同。
- **尚未进行游戏内加载和航行测试。**

## 游戏存档
已同步独立存档：{save}
原有 Save1 及其他存档不覆盖。

## 编组
{groups}

## 来源与校验
原始 OBJ：E:\\海军素材\\模型\\彼得罗巴甫洛夫斯克\\彼得罗船体.obj
原始 OBJ SHA256：{R['source_sha256']}
Save1 参考快照 SHA256：{R['Save1_reference_sha256']}
最终存档 SHA256：{sha}
'''
(O/'使用说明.md').write_text(readme,'utf8')
manifest=dict(file=str(output),installed_file=str(save),sha256=sha,parts=V['parts'],shafts_and_supports=40,installation_verified=True,game_runtime_test=False)
(O/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8');(D/'delivery.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
archive=O.with_suffix('.zip')
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in sorted(O.rglob('*')):
  if p.is_file():z.write(p,p.relative_to(O.parent))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None and hashlib.sha256(z.read('Petropavlovsk_V1/'+name)).hexdigest()==sha
(D/'STATE.md').write_text(f'''# 彼得罗 V1 已交付
最终文件：{output}
游戏独立存档：{save}
SHA256：{sha}
总计1930件；推进轴、前轴壳和支架合计40件；9个0号炮座；5层水线分色；双舵另组36件。
权威输入为本轮 OBJ，scale=1。旧项目的15倍缩放不适用于本 OBJ。Save1 仅用于艏尖拓扑参考。
最终校验 validation.json；源/成品推进结构对比 propulsion_* 图片；全船实际XML预览 generated_*。
源纹理侧视图水线参考暂存在 source_waterline_reference.png（若存在），Y≈+0.65m。
builder入口build.py，环境为 codex-primary-runtime 的Python3.12，PYTHONPATH使用旧项目work/pylibs。Blender渲染前清除PYTHONPATH以避免Python版本冲突。
不要重新运行旧的圆锥前轴壳方案；最终前轴壳按源截面8件/侧，圆轴和后轴套按源轴线12件，斜撑12件。
尚未游戏内测试。
''','utf8')
print(json.dumps(manifest,ensure_ascii=False,indent=2));print(str(archive))
