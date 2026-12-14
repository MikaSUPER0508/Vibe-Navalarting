from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json,hashlib,shutil,zipfile
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'validation.json').read_text('utf-8'));q=json.loads((D/'visual_review.json').read_text('utf-8'));pv=json.loads((D/'after/after_render.json').read_text('utf-8'));f=Path(s['file'])
assert v['passed'] and q['passed'] and sha(f)==s['sha256']==v['sha256']==q['sha256']==pv['sha256']
O=R/'outputs/St_Vincent_V17_Aligned_Joins';O.mkdir(exist_ok=True);shutil.copy2(f,O/f.name)
for name in ['summary.json','validation.json','visual_review.json','window_visibility.json','open_gallery_proof.json','source_fidelity.json','installation.json','STATE.md']:
 if (D/name).exists():shutil.copy2(D/name,O/name)
P=O/'previews';P.mkdir(exist_ok=True)
for name in ['after_render.json']+[f'after_{view}.png' for view in pv['views']]:shutil.copy2(D/'after'/name,P/name)
for scope in ['upper','lower']:
 T=O/scope;T.mkdir(exist_ok=True)
 for p in (D/scope).iterdir():
  if p.is_file() and p.suffix in ['.md','.json'] and p.name not in ['patch.json','inventory.json','source_sections.json','wall_faces.json','fitted_rings.json']:shutil.copy2(p,T/p.name)
(O/'说明.txt').write_text(f'圣文森特舰桥V17，共{s["parts"]}件。依据原OBJ重做曲台基座、帽沿及下部塔基的共用边界与斜率，清理短小补片和不必要的封边。平面尽量采用完整四边体；保留窗台曲线、真实帽檐缺口和圆舷窗。移开检查的塔基保持原摆放位置。原V16保留。已离线核验原生几何与预览，未进行游戏内加载测试。\n','utf-8')
manifest=dict(file=f.name,sha256=sha(f),parts=s['parts'],input_sha256=s['input_sha256'],game_runtime_test=False,files=[dict(file=p.relative_to(O).as_posix(),sha256=sha(p)) for p in sorted(O.rglob('*')) if p.is_file() and p.name!='manifest.json'])
(O/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8');archive=R/'outputs/St_Vincent_V17_Aligned_Joins.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in O.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(O).as_posix())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for p in O.rglob('*'):
  if p.is_file():assert hashlib.sha256(z.read(p.relative_to(O).as_posix())).hexdigest()==sha(p)
C=R/'outputs/checkpoints'/(datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y%m%d_%H%M%S')+'_V17_aligned_joins');C.mkdir(parents=True);shutil.copy2(f,C/f.name)
for p in D.rglob('*'):
 if p.is_file() and '__pycache__' not in p.parts and p.suffix in ['.py','.json','.md','.na']:
  t=C/'work/seams_v17'/p.relative_to(D);t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,t)
result=dict(file=str(f),parts=s['parts'],sha256=sha(f),archive=str(archive),archive_verified=True,checkpoint=str(C),delivery=str(O));(D/'delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
