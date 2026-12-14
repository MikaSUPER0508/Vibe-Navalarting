from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json,hashlib,shutil,zipfile
R=Path(__file__).resolve().parents[2];D=Path(__file__).parent;sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
s=json.loads((D/'summary.json').read_text('utf-8'));v=json.loads((D/'independent_validation.json').read_text('utf-8'));q=json.loads((D/'visual_review.json').read_text('utf-8'));pv=json.loads((D/'after/after_render.json').read_text('utf-8'));f=Path(s['file'])
assert v['passed'] and q['passed'] and sha(f)==s['sha256']==v['sha256']==q['sha256']==pv['sha256']
assert s['parts']<=1500
O=R/'outputs/St_Vincent_V16_FrontWall';O.mkdir(exist_ok=True);shutil.copy2(f,O/f.name)
for filename in ['summary.json','validation.json','independent_validation.json','visual_review.json','window_visibility.json','porthole_proof.json','geometry_proof.json','planar_rebuild.json','mapping.json','installation.json']:
 if (D/filename).exists():shutil.copy2(D/filename,O/filename)
P=O/'previews';P.mkdir(exist_ok=True)
for name in ['after_render.json']+[f'after_{view}.png' for view in pv['views']]:shutil.copy2(D/'after'/name,P/name)
Q=O/'reference_review';Q.mkdir(exist_ok=True)
for name in ['REPORT.md','rebuild_boundaries.json','actual_shoulder_profile.json']:
 if (R/'work/local_v16_reference'/name).exists():shutil.copy2(R/'work/local_v16_reference'/name,Q/name)
(O/'说明.txt').write_text(f'圣文森特舰桥V16，{s["parts"]}件。根据用户红框，对照原OBJ重做圆舷窗后的正前墙、侧肩和局部平台接边；去除错误V形尖脊及外露窄框/尖条，保留圆舷窗、窗台曲线和原肩面帽檐缺口。以用户当前V15为基准，原V15保留。离线几何及目视核验通过，未进行游戏内加载测试。\n','utf-8')
manifest=dict(file=f.name,parts=s['parts'],sha256=sha(f),input_sha256=s['input_sha256'],game_runtime_test=False,files=[dict(file=p.relative_to(O).as_posix(),sha256=sha(p)) for p in sorted(O.rglob('*')) if p.is_file() and p.name!='manifest.json'])
(O/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf-8')
archive=R/'outputs/St_Vincent_V16_FrontWall.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in O.rglob('*'):
  if p.is_file():z.write(p,p.relative_to(O).as_posix())
with zipfile.ZipFile(archive) as z:
 assert z.testzip() is None
 for p in O.rglob('*'):
  if p.is_file():assert hashlib.sha256(z.read(p.relative_to(O).as_posix())).hexdigest()==sha(p)
C=R/'outputs/checkpoints'/(datetime.now(ZoneInfo('Asia/Shanghai')).strftime('%Y%m%d_%H%M%S')+'_V16_front_wall');C.mkdir(parents=True)
shutil.copy2(f,C/f.name)
for folder in ['work/local_v16','work/local_v16_reference','work/tools']:
 for p in (R/folder).rglob('*'):
  if p.is_file() and p.suffix in ['.py','.json','.md','.na','.obj'] and '__pycache__' not in p.parts:
   t=C/p.relative_to(R);t.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,t)
shutil.copy2(R/'继续工作.md',C/'继续工作.md')
result=dict(file=str(f),parts=s['parts'],sha256=sha(f),archive=str(archive),archive_verified=True,delivery=str(O),checkpoint=str(C))
(D/'delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf-8');print(json.dumps(result,ensure_ascii=False,indent=2))
