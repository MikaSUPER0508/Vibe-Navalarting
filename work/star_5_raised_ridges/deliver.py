from pathlib import Path
import json,hashlib,shutil,os,uuid,zipfile
from PIL import Image
D=Path(__file__).parent;W=D.parents[1];NAME='五角星_原生5件';out=W/'outputs'/'FivePointStar_Raised_5Parts';live=Path(r'C:\Users\11596\AppData\LocalLow\RZEntertainment\NavalArt\CustomParts')/NAME;asset=D/'candidate'/NAME;digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();qa=json.loads((D/'validation.json').read_text('utf8'));manifest=json.loads((D/'input'/'manifest.json').read_text('utf8'));render=json.loads((D/'previews'/'render.json').read_text('utf8'))
candidate=asset/(NAME+'.napart');assert qa['passed'] and digest(candidate)==qa['output_sha256']==render['sha256'];im=Image.open(D/'previews'/'thumbnail.png');assert im.size==(512,512) and im.mode=='RGBA' and im.getchannel('A').getextrema()==(0,255)
shutil.copy2(D/'previews'/'thumbnail.png',asset/(NAME+'.png'))
for suffix in ['.napart','.png']:
 name=NAME+suffix;current=digest(live/name);expected=manifest[name]['sha256'];new=digest(asset/name);assert current in [expected,new],f'Concurrent user edit detected in {live/name}'
out.mkdir(parents=True,exist_ok=True)
def copy_checked(source,target):
 source,target=Path(source),Path(target);target.parent.mkdir(parents=True,exist_ok=True)
 if target.exists():assert digest(source)==digest(target),f'Refusing to overwrite another artifact: {target}'
 else:shutil.copy2(source,target)
 assert digest(source)==digest(target)
installation=[]
for suffix in ['.napart','.png']:
 name=NAME+suffix;source=asset/name;target=live/name;backup=out/'backup'/NAME/name;copy_checked(D/'input'/name,backup);copy_checked(source,out/'CustomParts'/NAME/name);expected=manifest[name]['sha256'];new=digest(source)
 if digest(target)!=new:
  assert digest(target)==expected
  temp=target.with_name('.'+name+'.'+uuid.uuid4().hex+'.tmp');shutil.copy2(source,temp);assert digest(temp)==new;assert digest(target)==expected;os.replace(temp,target)
 assert digest(target)==new;installation.append(dict(file=str(target),sha256=new,previous_sha256=expected,backup=str(backup)))
for view in render['views']:copy_checked(D/'previews'/(view+'.png'),out/'previews'/(view+'.png'))
for file in ['build_report.json','validation.json']:copy_checked(D/file,out/file)
for file in ['build.py','validate.py','render.py']:copy_checked(D/file,out/'stage'/'star_5_raised_ridges'/file)
for file in D.joinpath('input').iterdir():
 if file.is_file():copy_checked(file,out/'stage'/'star_5_raised_ridges'/'input'/file.name)
copy_checked(D.parent/'tools'/'native_io.py',out/'stage'/'tools'/'native_io.py');copy_checked(D.parent/'shaft_20261114'/'native_geometry.py',out/'stage'/'shaft_20261114'/'native_geometry.py')
readme=f'''# 立体五棱五角星 — 严格5件

已更新游戏自定义零件：{live}

构造：每个尖角使用一个701顶点实体，共5件。中心向前凸起，分别向五个尖角形成五条棱线，正面共有十个独立斜面；各棱线为实际几何。
尺寸：沿用原五角轮廓，高1米、宽约1.05146米，中心凸起0.12米，平背。颜色红色，可整体缩放和旋转。

原有 .napart 和缩略图已备份在 backup/{NAME}。本次仅更新五角星，舰船存档未作修改。
CustomParts/{NAME} 中为新版原生零件及512像素透明缩略图；previews 中为实际XML生成的正面、斜视和侧视图。

离线检查已核验：实际零件数5、正体积与原生面绕序、五条凸棱、五条谷线、十个正面斜面、平背、轮廓及共享边界连续。尚未在游戏内加载复验。

新版 SHA-256：{qa['output_sha256']}
'''
(out/'说明.md').write_text(readme,'utf8');archive=W/'outputs'/'FivePointStar_Raised_5Parts.zip';assert not archive.exists(),'Archive already exists; preserve previous delivery.'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in sorted(out.rglob('*')):
  if p.is_file():z.write(p,Path(out.name)/p.relative_to(out))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
result=dict(installed_folder=str(live),installed_part=str(live/(NAME+'.napart')),parts=5,relief_height_m=.12,front_facets=10,sha256=digest(live/(NAME+'.napart')),preview=str(out/'previews'/'angle.png'),front_preview=str(out/'previews'/'front.png'),archive=str(archive),backup_folder=str(out/'backup'/NAME),files=installation,game_runtime_test=False)
(D/'delivery.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');print(json.dumps({k:v for k,v in result.items() if k!='files'},ensure_ascii=True,indent=2))
