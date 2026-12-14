from pathlib import Path
import json,hashlib,shutil,zipfile,datetime
D=Path(__file__).parent;W=D.parents[1];out=W/'outputs'/'Petropavlovsk_V7_OBJ_SeamRepair';saves=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves');name='Petropavlovsk_V7_OBJ_SeamRepair.na';digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
report=json.loads((D/'build_report.json').read_text('utf8'));qa=json.loads((D/'validation.json').read_text('utf8'));manifest=json.loads((D/'previews'/'hull_render.json').read_text('utf8'));live=saves/'Petropavlovsk_V6_Flush_Hull.na'
assert qa['passed'] and digest(live)==report['input_sha256'],'Live user input changed; rebase before delivery.'
assert digest(D/'candidate.na')==manifest['sha256']==qa['output_sha256']
out.mkdir(parents=True,exist_ok=True)
def copy_checked(src,dst):
 dst=Path(dst);dst.parent.mkdir(parents=True,exist_ok=True)
 if dst.exists():assert digest(dst)==digest(src),f'Refusing to overwrite different file: {dst}'
 else:shutil.copy2(src,dst)
 assert digest(dst)==digest(src)
copy_checked(D/'candidate.na',out/name);copy_checked(D/'candidate.na',saves/name);copy_checked(D/'input.na',out/'backup'/'User_V6_before_V7_20261115.na');copy_checked(D/'validation.json',out/'validation.json');copy_checked(D/'mesh_audit.json',out/'geometry_audit.json')
for view in manifest['views']:copy_checked(D/'previews'/f'hull_{view}.png',out/'previews'/f'{view}.png')
readme=f'''# 彼得罗巴甫洛夫斯克 V7

存档：{name}
件数：{qa['parts']} / 3000（原用户存档 {qa['original_input_parts']} 件）。
已放入 NavalArt 的 ShipSaves 目录，旧版文件完整保留。

本轮修改：
- 舰首按原 OBJ 截面分层取形；采用少量水平层与斜向艏部段，保留原模型上沿平直外缘，去掉舰尖环及突出挡板，使用普通平头。
- 清除错误横跨甲板的灰色船体面，甲板铺一层；外沿使用舰体蓝色 687C88，木甲板独立颜色 675B4A，保留 Wooden 属性。
- 舰体中前段的主要水上侧板为 {qa['main_forward_side_panels']} 件；水线保留五层横向渐变，水下减少长条三角面。
- 锚坑简化为 {qa['anchor_pocket_parts']} 件对称全宽原生 701 实体，中央甲板一块；锚坑左右不贯通。省略原 OBJ 的凸出挡板及细碎表面。
- 接齐后部与新船体的连接截面及斜率，修复标出的大接缝。只将指定水线上方棱线收柔，最大横向调整约 {report['maximum_chine_displacement_m']*100:.1f} 厘米。
- 已确认的舰尾端部 {qa['accepted_stern_cap_parts_preserved']} 件与输入存档逐项相同；此次没有重建端部。
- 其余 {qa['unchanged_hardware_and_user_parts']} 件逐项保留，包括全部 {qa['propulsion_parts_preserved']} 件推进轴及支架、0 号件炮座、上层建筑位置、三座模组炮塔，以及用户的删除操作。

核验：
- 原生 701 顶点实体、对称与正体积检查通过；本轮新建船体中未发现超过 2 毫米的接边错位，未检测到翻折实体。
- 预览由最终存档的实际顶点生成，按原生零件各面的法线方式显示。图片为离线几何预览，木纹用平色显示；三座模组炮塔网格未参与预览，原存档零件数据均保留。
- 尚未在游戏中加载复验。

原 OBJ SHA-256：{qa['source_obj_sha256']}
输入 SHA-256：{qa['input_sha256']}
输出 SHA-256：{qa['output_sha256']}

backup/User_V6_before_V7_20261115.na 是修改前用户存档的原样备份。
'''
(out/'说明.md').write_text(readme,'utf8')
archive=W/'outputs'/'Petropavlovsk_V7_OBJ_SeamRepair.zip'
assert not archive.exists(),'Archive already exists; do not overwrite an unknown delivery.'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(out.rglob('*')):
  if p.is_file():z.write(p,Path(out.name)/p.relative_to(out))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
result=dict(file=str(out/name),installed=str(saves/name),archive=str(archive),parts=qa['parts'],sha256=digest(saves/name),before_backup=str(out/'backup'/'User_V6_before_V7_20261115.na'),previews=manifest['views'],game_runtime_test=False)
(D/'delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');print(json.dumps(result,ensure_ascii=True,indent=2))
