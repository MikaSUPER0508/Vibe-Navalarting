from pathlib import Path
import json,hashlib,shutil,zipfile
from PIL import Image
D=Path(__file__).parent;W=D.parents[1];saves=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves');custom=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts');out=W/'outputs'/'Petropavlovsk_V9_Railings_Centered';name='Petropavlovsk_V9_Railings_Centered.na';star_name='五角星_原生5件';digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
qa=json.loads((D/'validation.json').read_text('utf8'));build=json.loads((D/'build_report.json').read_text('utf8'));star=json.loads((D/'star_report.json').read_text('utf8'));ship_render=json.loads((D/'previews'/'ship_render.json').read_text('utf8'));star_render=json.loads((D/'previews'/'star_render.json').read_text('utf8'));live=saves/'Petropavlovsk_V8_Soft_Bow_Anchor.na'
assert qa['passed'] and digest(live)==qa['input_sha256'],'Live V8 changed; rebase before delivery.'
assert digest(D/'candidate.na')==qa['output_sha256']==ship_render['sha256']
star_file=D/star_name/(star_name+'.napart');assert digest(star_file)==star['sha256']==star_render['sha256']
thumb=D/'previews'/'star_thumbnail.png';im=Image.open(thumb);assert im.size==(512,512) and im.mode=='RGBA' and im.getchannel('A').getextrema()==(0,255)
def copy_checked(a,b):
 a,b=Path(a),Path(b);b.parent.mkdir(parents=True,exist_ok=True)
 if b.exists():assert digest(a)==digest(b),f'Refusing to overwrite a different file: {b}'
 else:shutil.copy2(a,b)
 assert digest(a)==digest(b)
copy_checked(thumb,D/star_name/(star_name+'.png'))
copy_checked(D/'candidate.na',out/name);copy_checked(D/'candidate.na',saves/name);copy_checked(D/'input.na',out/'backup'/'User_V8_before_V9.na')
for suffix in ['.napart','.png']:
 source=D/star_name/(star_name+suffix);copy_checked(source,custom/star_name/source.name);copy_checked(source,out/'CustomParts'/star_name/source.name)
for filename in ['validation.json','star_report.json']:copy_checked(D/filename,out/filename)
for view in ship_render['views']:copy_checked(D/'previews'/f'ship_{view}.png',out/'previews'/f'{view}.png')
copy_checked(D/'previews'/'star_angle.png',out/'previews'/'star_angle.png')
text=f'''# 彼得罗巴甫洛夫斯克 V9 与五角星

## V9

文件：{name}
总数：{qa['total_parts']} / 3000 件。
已安装到游戏 ShipSaves 文件夹，V8 原文件保留。

- 上层建筑和烟囱共 {qa['original_parts_recentered']} 件整体向左平移 {abs(qa['assembly_shift_x_m']):.5f} 米，回到 X=0 中轴；相对位置、纵向位置、高度、旋转和形状均保留。
- 参考 St Vincent 圆立柱做法，沿主甲板外沿安装 {qa['rail_posts']} 根细立柱，高约1.1米、直径0.035米、间距约3米；补充三道直径0.018米的细横杆，共 {qa['rail_bars']} 件。
- 栏杆沿实际甲板向内收0.18米；柱根嵌入甲板0.025米。锚坑开口和舰尖留空，已检查全部柱脚、三道横杆连接及与上层建筑、炮座的避让。
- 除上层建筑整体移回中轴外，其余 {qa['original_parts_preserved']} 件原存档零件字段逐项保持。V8的船头、船尾、锚坑、分色、甲板、推进轴和用户涂色均保留。
- 栏杆加入原有 Deck perimeter 编组，保留全部10个编组及用户原有自定义选择组。

## 独立五角星

名称：{star_name}
已安装：{custom/star_name}

五角星由5件闭合原生701顶点零件构成，红色，整体高度1米、厚度0.04米，可整体缩放和旋转。
文件夹包含同名 .napart 与512像素透明背景缩略图，可作为独立自定义零件调用。五角星没有装入V9船体。

## 检查与备份

文件结构、原件保留、回中轴平移、栏杆落点、连接与建筑避让检查均通过。预览由最终文件的实际原生零件生成；离线预览未显示三座模组炮塔的网格，其存档数据完整保留。木纹以平色显示。
尚未在游戏内加载复验。

backup/User_V8_before_V9.na 为修改前当前用户V8存档的原样备份。
输入SHA-256：{qa['input_sha256']}
V9 SHA-256：{qa['output_sha256']}
五角星SHA-256：{star['sha256']}
'''
(out/'说明.md').write_text(text,'utf8')
archive=W/'outputs'/'Petropavlovsk_V9_Railings_Centered_and_Star.zip';assert not archive.exists(),'Archive already exists; preserve existing delivery.'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(out.rglob('*')):
  if p.is_file():z.write(p,Path(out.name)/p.relative_to(out))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
result=dict(ship_file=str(out/name),installed_ship=str(saves/name),star_folder=str(custom/star_name),star_file=str(custom/star_name/(star_name+'.napart')),archive=str(archive),ship_parts=qa['total_parts'],star_parts=5,ship_sha256=digest(saves/name),star_sha256=digest(custom/star_name/(star_name+'.napart')),input_backup=str(out/'backup'/'User_V8_before_V9.na'),previews_verified=True,game_runtime_test=False)
(D/'delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');print(json.dumps(result,ensure_ascii=True,indent=2))
