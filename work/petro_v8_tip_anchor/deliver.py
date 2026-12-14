from pathlib import Path
import json,hashlib,shutil,zipfile
D=Path(__file__).parent;W=D.parents[1];out=W/'outputs'/'Petropavlovsk_V8_Soft_Bow_Anchor';saves=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\ShipSaves');live=saves/'Petropavlovsk_V7_OBJ_SeamRepair.na';name='Petropavlovsk_V8_Soft_Bow_Anchor.na';digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
qa=json.loads((D/'validation.json').read_text('utf8'));report=json.loads((D/'build_report.json').read_text('utf8'));render=json.loads((D/'previews'/'hull_render.json').read_text('utf8'));joins=json.loads((D/'join_normals.json').read_text('utf8'))
assert qa['passed'] and digest(live)==report['input_sha256'],'The live user save changed; rebase before installing.'
assert digest(D/'candidate.na')==qa['output_sha256']==render['sha256']
out.mkdir(parents=True,exist_ok=True)
def copy_checked(a,b):
 b=Path(b);b.parent.mkdir(parents=True,exist_ok=True)
 if b.exists():assert digest(a)==digest(b),f'Refusing to overwrite different file: {b}'
 else:shutil.copy2(a,b)
 assert digest(a)==digest(b)
copy_checked(D/'candidate.na',out/name);copy_checked(D/'candidate.na',saves/name);copy_checked(D/'input.na',out/'backup'/'User_V7_before_V8.na');copy_checked(D/'validation.json',out/'validation.json');copy_checked(D/'join_normals.json',out/'join_normals.json')
for view in render['views']:copy_checked(D/'previews'/f'hull_{view}.png',out/'previews'/f'{view}.png')
readme=f'''# 彼得罗巴甫洛夫斯克 V8 — 艏尖过渡与锚坑

存档：{name}
总件数：{qa['parts']} / 3000。

本次以你当前保存过的 V7 为底稿，仅处理艏尖斜向接边、相邻蓝色外缘，以及锚坑内壁。

- 红圈所示接边前后两段改为连续曲面，柔化原有大折角；蓝色甲板外缘采用同一条曲线接合。保留平头、上沿直线及原有分色。
- 锚坑从 14 件适量增加到 {qa['new_anchor_pocket_total']} 件，补充内壁的轻微曲面细节；开口轮廓、单块中央甲板及左右不贯通的结构保持。
- 范围外 {qa['unchanged_existing_parts']} 个零件的字段与输入存档逐项相同，包括舰尾、船体主体、推进轴与支架、炮座和上层建筑。你自行改成蓝色的甲板涂色已保留。
- 本轮原有 22 个局部零件由 {qa['new_parts']} 个原生 701 顶点实体替换；增加的件数用于局部过渡，各对称船体零件均为单块全宽实体。

核验：新建实体均为正体积，未检测到翻折或超过 2 毫米的接边错位。红圈接边的离线法线抽样中位差由约 {joins['0.875']['before']['median_degrees']:.1f}° 降至约 {joins['0.875']['after']['median_degrees']:.1f}°。
预览由最终存档的实际顶点生成，采用原生零件的各面独立法线方式；尚未在游戏内加载复验。

已安装至：{saves/name}
旧 V7 文件保留，backup/User_V7_before_V8.na 为修改前当前用户存档的原样备份。

输入 SHA-256：{qa['input_sha256']}
输出 SHA-256：{qa['output_sha256']}
'''
(out/'说明.md').write_text(readme,'utf8')
archive=W/'outputs'/'Petropavlovsk_V8_Soft_Bow_Anchor.zip';assert not archive.exists(),'Delivery archive already exists.'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(out.rglob('*')):
  if p.is_file():z.write(p,Path(out.name)/p.relative_to(out))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
delivery=dict(file=str(out/name),installed=str(saves/name),archive=str(archive),parts=qa['parts'],sha256=digest(saves/name),input_backup=str(out/'backup'/'User_V7_before_V8.na'),preview_tip=str(out/'previews'/'tip_close.png'),preview_anchor=str(out/'previews'/'anchor_center.png'),game_runtime_test=False)
(D/'delivery.json').write_text(json.dumps(delivery,ensure_ascii=False,indent=2),'utf8');print(json.dumps(delivery,ensure_ascii=True,indent=2))
