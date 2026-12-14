from pathlib import Path
import json,hashlib,shutil,os,datetime,zipfile

D=Path(__file__).parent;workspace=D.parent.parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
sources=json.loads((D/'input_sources.json').read_text('utf8'))
validation=json.loads((D/'validation.json').read_text('utf8'))
renders=json.loads((D/'previews'/'render_manifest.json').read_text('utf8'))
candidate=D/'candidate.na';candidate_hash=sha(candidate)
assert validation['passed'] and validation['candidate_sha256']==candidate_hash==renders['candidate_sha256']
live=Path(sources['ship']['path']);asset=Path(sources['star']['path'])
assert sha(live)==sources['ship']['sha256'],'V9 changed; three-way reconciliation required'
assert sha(asset)==sources['star']['sha256']
name='Petropavlovsk_V10_Bow_Stars'
target=live.parent/(name+'.na')
assert not target.exists(),f'New target already exists: {target}'
out=workspace/'outputs'/name
assert not out.exists(),f'Delivery directory already exists: {out}'
out.mkdir(parents=True)
stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
checkpoint=workspace/'outputs'/'checkpoints'/(stamp+'_V10_Bow_Stars')
backup=checkpoint/'before';backup.mkdir(parents=True)
backups=[]
for p in sorted(live.parent.glob(live.stem+'.*')):
    q=backup/p.name;shutil.copy2(p,q)
    assert sha(q)==sha(p)
    backups.append(dict(source=str(p),backup=str(q),sha256=sha(q)))
assert sha(backup/live.name)==sources['ship']['sha256']
shutil.copy2(D/'star.napart',backup/'star_source.napart')

# Publish a fresh version. No replacement of V9, and no deletion or merging.
pending=target.with_suffix('.pending.na')
with pending.open('xb') as f:f.write(candidate.read_bytes())
assert sha(pending)==candidate_hash
assert sha(live)==sources['ship']['sha256'],'V9 changed before publication'
assert not target.exists()
os.rename(pending,target)
assert sha(target)==candidate_hash
shutil.copy2(candidate,out/(name+'.na'))
shutil.copytree(D/'previews',out/'previews')
for file in ['build_manifest.json','validation.json','input_sources.json','contact_study.json']:
    shutil.copy2(D/file,out/file)
shutil.copytree(backup,out/'before')

recovery=out/'recovery'/'work'/'petro_star_mount';recovery.mkdir(parents=True)
for file in ['input.na','star.napart','input_sources.json','input_audit.json','audit_input.py','contact.py','build.py','validate.py','render.py','candidate.na','build_manifest.json','validation.json']:
    shutil.copy2(D/file,recovery/file)
helper=out/'recovery'/'work'/'shaft_20261114';helper.mkdir()
shutil.copy2(D.parent/'shaft_20261114'/'native_geometry.py',helper/'native_geometry.py')
installation=dict(installed=True,target=str(target),candidate_sha256=candidate_hash,
    source_V9=str(live),source_V9_sha256=sources['ship']['sha256'],source_V9_unchanged=sha(live)==sources['ship']['sha256'],
    actual_part_records=3006,star_native_parts_per_side=5,removed_parts=0,merged_parts=0,
    changed_original_ids=[26,27,28,29,30,31],added_ids=[14698,14699,14700,14701,14702,14703],
    backups=backups,checkpoint=str(checkpoint),delivery=str(out),game_runtime_test=False)
for parent in [D,out,checkpoint]:
    (parent/'installation.json').write_text(json.dumps(installation,ensure_ascii=False,indent=2),'utf8')
readme='''V10 船头双侧五角星

沿用当前V9中已有星标的大小、倾角和纵向位置，背面按实际船壳表面适配。
两侧各由5个原生701零件构成，保留五条凸棱，中心凸起约0.12米。
背面全幅位于船壳内约0.30—0.65毫米，边缘无悬空缝隙。

遵照“不用合并”：未删除、未合并任何原有零件。原有船体、栏杆、上层建筑、炮塔及编组保持原样。
在原有3000条零件记录基础上新增另一侧星标（5个701零件及1个组合容器），合计3006条。
原V9和CustomParts里的独立五角星资产均保留。

离线检查：最终XML实际网格、两侧对称、正体积、10个凸棱面/侧、背面全幅贴合，以及每侧13033个直接船壳三角面采样均通过。
预览采用原生701面组法线。250组合容器无可见网格，其内部701已渲染；3个模组炮塔网格未在离线预览中显示，存档中仍完整保留。
尚未在游戏内加载验证。

before 为本次修改前当前V9及伴随文件的备份；recovery 保存输入快照、构造、检查和几何解析器。
安装目标和哈希见 installation.json。无需覆盖V9，直接载入新V10存档。
'''
(out/'说明.txt').write_text(readme,'utf8')
manifest={str(p.relative_to(out)).replace('\\','/'):sha(p) for p in out.rglob('*') if p.is_file()}
(out/'files_sha256.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
zip_path=workspace/'outputs'/(name+'.zip')
assert not zip_path.exists()
with zipfile.ZipFile(zip_path,'x',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for p in sorted(out.rglob('*')):
        if p.is_file():z.write(p,str(p.relative_to(out)))
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    for rel,h in manifest.items():assert hashlib.sha256(z.read(rel)).hexdigest()==h
assert sha(live)==sources['ship']['sha256']
state=dict(status='complete_offline_and_installed',candidate_sha256=candidate_hash,target=str(target),
    parts=3006,delivery=str(out),archive=str(zip_path),archive_sha256=sha(zip_path),game_runtime_test=False)
(D/'STATE.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),'utf8')
print(json.dumps(state,ensure_ascii=True,indent=2))
