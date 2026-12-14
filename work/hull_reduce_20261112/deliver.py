from pathlib import Path
from datetime import datetime
import argparse,hashlib,json,shutil,zipfile
D=Path(__file__).parent;R=D.parents[1]
S=Path('C:/Users/11596/AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/HMS St Vincent V13 - Completed Hull and Save1 Bow.na')
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ap=argparse.ArgumentParser();ap.add_argument('--install',action='store_true');a=ap.parse_args()
if a.install:
 r=json.loads((D/'delivery.json').read_text('utf-8'));p=Path(r['file'])
 assert sha(p)==r['sha256']
 assert sha(S)==r['input_sha256'],'Current ShipSaves was edited again; preserve it and merge changes before installation.'
 backup=Path(r['checkpoint'])/'before'/S.name
 assert sha(backup)==r['input_sha256']
 shutil.copy2(p,S);assert sha(S)==r['sha256']
 result=dict(installed_file=str(S),sha256=sha(S),parts=r['parts'],before_parts=r['before_parts'],saved=r['saved'],backup=str(backup),byte_verified=True,game_runtime_test=False)
 for d in [D,Path(r['checkpoint'])]:(d/'installation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8')
 print(json.dumps(result,ensure_ascii=False,indent=2));raise SystemExit
latest=(D/'latest_validation_summary.json').exists()
v=json.loads((D/('latest_validation_summary.json' if latest else 'validation.json')).read_text('utf-8'));vis=json.loads((D/('latest_visual_review.json' if latest else 'visual_review.json')).read_text('utf-8'))
model=D/('latest_candidate.na' if latest else 'candidate.na');inputfile=D/('latest_input.na' if latest else 'input.na')
assert v['passed'] and vis['passed'] and v['sha256']==vis['sha256']==sha(model)
stamp=datetime.now().strftime('%Y%m%d-%H%M%S');C=R/'outputs/checkpoints'/f'{stamp}_hull_reduction';C.mkdir(parents=True)
dest=C/'HMS St Vincent V13 - Optimized Hull.na';shutil.copy2(model,dest)
backup=C/'before'/S.name;backup.parent.mkdir();shutil.copy2(inputfile,backup)
assert sha(dest)==v['sha256'] and sha(backup)==v['input_sha256']
for p in D.rglob('*'):
 if not p.is_file() or '__pycache__' in p.parts or p.name in ['delivery.json','installation.json']:continue
 target=C/'resume'/p.relative_to(D);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)
readme=f'''# 船体零件精简阶段成果

基于当前实际ShipSaves V13（{v['before_parts']}件）精简为{v['after_parts']}件，共减少{v['saved']}件（{v['reduction_percent']:.2f}%）。

合并同完整材质、物理/装甲、编组设置的相邻原生实体；保留曲面表现，移除已完全被同类实体包含的3件冗余件。新几何保留5位小数，未涉及的{v['retained_xml_exact']}个原件XML精确保持，原生75和旋转零件保留。Waterline仍为1组。当前用户的编辑位置与配色按实际输入保留。

独立检查覆盖首轮合并组件1120600个实际F表面样点，最大表面距离0.00001688米；之后3个重叠直棱柱以同脚印和连续高度区间证明并集等价。最终五视图对照、全部原件映射、材质/物理/装甲/编组核验通过。

外观、静态几何、文件写入核验属于离线验证，尚未在游戏中加载。质量/性能实际表现待游戏内确认。

输入SHA256：{v['input_sha256']}
成果SHA256：{v['sha256']}

before目录为精确修改前原文件；resume目录含建模代码、验证、实际XML渲染及可恢复记录。
'''
(C/'说明.md').write_text(readme,'utf-8')
manifest=[dict(file=p.relative_to(C).as_posix(),sha256=sha(p)) for p in C.rglob('*') if p.is_file()]
(C/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
archive=R/'outputs'/f'St_Vincent_V13_Hull_Optimized_{stamp}.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in C.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(C).as_posix())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for item in manifest:assert hashlib.sha256(z.read(item['file'])).hexdigest()==item['sha256']
r=dict(file=str(dest),checkpoint=str(C),archive=str(archive),input_sha256=v['input_sha256'],sha256=v['sha256'],parts=v['after_parts'],before_parts=v['before_parts'],saved=v['saved'],archive_verified=True)
(D/'delivery.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(r,ensure_ascii=False,indent=2))
