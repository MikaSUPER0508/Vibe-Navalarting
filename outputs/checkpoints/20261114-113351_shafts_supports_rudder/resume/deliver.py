from pathlib import Path
from datetime import datetime
import argparse,json,hashlib,shutil,zipfile,os
D=Path(__file__).parent;R=D.parents[1]
S=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/HMS St Vincent V13 - Completed Hull.na')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ap=argparse.ArgumentParser();ap.add_argument('--install',action='store_true');a=ap.parse_args()
if a.install:
 r=json.loads((D/'delivery.json').read_text('utf-8'));p=Path(r['file']);backup=Path(r['backup'])
 assert sha(p)==r['sha256'] and sha(backup)==r['input_sha256']
 assert sha(S)==r['input_sha256'],'User changed current ShipSaves: inspect and merge without overwriting their newer edits.'
 pending=S.with_name(S.name+'.codex-shafts.pending');shutil.copy2(p,pending);assert sha(pending)==r['sha256']
 assert sha(S)==r['input_sha256'],'Current ShipSaves changed while preparing atomic installation.'
 os.replace(pending,S);assert sha(S)==r['sha256']
 result=dict(installed_file=str(S),sha256=sha(S),parts=r['parts'],shafts=r['shafts'],supports=r['supports'],propulsion_total=r['propulsion_total'],rudder=r['rudder'],backup=str(backup),byte_verified=True,game_runtime_test=False)
 for folder in [D,Path(r['checkpoint'])]:(folder/'installation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
 print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit
v=json.loads((D/'final_validation.json').read_text('utf-8'));vis=json.loads((D/'visual_review.json').read_text('utf-8'))
assert v['passed'] and vis['passed'] and v['sha256']==vis['sha256']==sha(D/'final_candidate.na')
assert v['propulsion_total']<=40 and v['rudder_parts']<=10
support=json.loads((D/'reference/support_validation.json').read_text('utf-8'));assert support['passed']
rudder=json.loads((D/'rudder/validation.json').read_text('utf-8'));assert rudder['passed']
stamp=datetime.now().strftime('%Y%m%d-%H%M%S');C=R/'outputs/checkpoints'/f'{stamp}_shafts_supports_rudder';C.mkdir(parents=True)
dest=C/S.name;shutil.copy2(D/'final_candidate.na',dest)
backup=C/'before'/S.name;backup.parent.mkdir();shutil.copy2(D/'input.na',backup)
assert sha(dest)==v['sha256'] and sha(backup)==v['input_sha256']
for p in S.parent.iterdir():
 if p.is_file() and p!=S and (p.stem==S.stem or p.name.startswith(S.name+'.')) and not p.name.endswith('.pending'):shutil.copy2(p,backup.parent/p.name)
for p in D.rglob('*'):
 if p.is_file() and '__pycache__' not in p.parts and p.name not in ['delivery.json','installation.json']:
  target=C/'resume'/p.relative_to(D);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
for name in ['render_native.py','native_io.py']:
 p=D.parent/'tools'/name
 if p.exists():(C/'tools').mkdir(exist_ok=True);shutil.copy2(p,C/'tools'/name)
readme=f'''# 四轴、支架及舵阶段成果

基于用户指定的当前Completed Hull.na（{v['input_parts']}件），对照原始圣文森特OBJ按15倍尺寸建造。

- 推进轴{v['propulsion_shaft_parts']}件，支架{v['support_parts']}件，合计{v['propulsion_total']}件（上限40）；该部分全部0号可调节船体。
- 舵叶及舵轴{v['rudder_parts']}件（上限10），替换原170–174共5块舵叶。
- 按用户要求删除示例螺旋桨4581及支架4583；不添加桨叶。
- 整船最终{v['output_parts']}件，其余{v['original_parts_xml_exact']}原件XML精确保留。
- 独立编组：推进轴及支架热键{v['propulsion_hotkey']}；舵热键{v['rudder_hotkey']}。原8编组及其他原生/模组零件保留。

轴线、长度、倾角及套体取自原OBJ；新圆截面使用原生0号的24边环，贴图取暗铜褐色调；支架与邻近船壳同色。舵的平衡缺口保留，后下圆角做低件数折线化，最大外轮廓近似差约0.303米、侧面面积对称差1.914%，详见轮廓叠加图；圆舵轴下延进入叶片0.179米以消除原参考的悬空。全部接触/对称/数量/新件5位精度/实际XML离线渲染检查通过。尚未进行游戏内加载验证。

输入SHA256：{v['input_sha256']}
成果SHA256：{v['sha256']}
OBJ SHA256：{v['source_obj_sha256']}

before目录为精确修改前备份；resume含各阶段模型、原生构造、参考参数、验证与四视图。tools含离线预览辅助。存档为原生.na，不依赖外部OBJ运行。
'''
(C/'说明.md').write_text(readme,'utf-8')
manifest=[dict(file=p.relative_to(C).as_posix(),sha256=sha(p)) for p in C.rglob('*') if p.is_file()]
(C/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
archive=R/'outputs'/f'St_Vincent_V13_Shafts_Supports_Rudder_{stamp}.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in C.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(C).as_posix())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for row in manifest:assert hashlib.sha256(z.read(row['file'])).hexdigest()==row['sha256']
r=dict(file=str(dest),backup=str(backup),checkpoint=str(C),archive=str(archive),input_sha256=v['input_sha256'],sha256=v['sha256'],parts=v['output_parts'],shafts=v['propulsion_shaft_parts'],supports=v['support_parts'],propulsion_total=v['propulsion_total'],rudder=v['rudder_parts'],archive_verified=True)
(D/'delivery.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(r,ensure_ascii=False,indent=2))
