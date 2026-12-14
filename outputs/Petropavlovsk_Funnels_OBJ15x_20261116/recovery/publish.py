from pathlib import Path
import sys,json,hashlib,shutil,zipfile,xml.etree.ElementTree as ET
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
from PIL import Image,ImageDraw,ImageFont
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
source=json.loads((D/'source_inventory.json').read_text(encoding='utf-8'))
assert digest(source['path'])==source['sha256'],'OBJ changed during modeling'
validation=json.loads((D/'validation.json').read_text(encoding='utf-8'))
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/CustomParts'
OUT=D.parent.parent/'outputs/Petropavlovsk_Funnels_OBJ15x_20261116'
assert not OUT.exists(),'Delivery directory already exists'
assets=[]
for mode in ['front','rear']:
    b=json.loads((D/(mode+'_build.json')).read_text(encoding='utf-8'));r=json.loads((D/(mode+'_render_manifest.json')).read_text(encoding='utf-8'));p=Path(b['path']);thumb=p.with_suffix('.png')
    assert validation[mode]['passed'] and validation[mode]['sha256']==digest(p)==b['sha256']==r['sha256']
    im=Image.open(thumb);assert im.size==(512,512) and im.mode=='RGBA' and im.getextrema()[3][0]==0 and im.getextrema()[3][1]==255
    assert not (LIVE/p.parent.name).exists(),'Existing custom part must not be overwritten'
    assets.append((mode,b,p))
OUT.mkdir(parents=True);(OUT/'CustomParts').mkdir();(OUT/'预览').mkdir();(OUT/'recovery').mkdir()
# Compose a factual model preview from the two final XML renders.
sheet=Image.new('RGB',(1600,1020),(81,88,98));draw=ImageDraw.Draw(sheet)
font=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',30);small=ImageFont.truetype(r'C:\Windows\Fonts\msyh.ttc',21)
for x,mode,title,parts in [(0,'front','前烟囱',102),(800,'rear','后烟囱及相连上层建筑',156)]:
    im=Image.open(D/'final_previews'/(mode+'_perspective.png')).convert('RGB');im.thumbnail((790,870));sheet.paste(im,(x+(800-im.width)//2,80+(870-im.height)//2));draw.text((x+30,24),title,font=font,fill=(238,242,245));draw.text((x+30,958),f'OBJ ×15  ·  {parts} 件  ·  原生可编辑',font=small,fill=(230,235,240))
sheet.save(OUT/'预览/两个烟囱预览.png')
for p in (D/'final_previews').glob('*.png'):shutil.copy2(p,OUT/'预览'/p.name)
for _,_,p in assets:shutil.copytree(p.parent,OUT/'CustomParts'/p.parent.name)
readme='''彼得罗巴甫洛夫斯克：两个烟囱自定义部件

已直接输出到本机 NavalArt 的 CustomParts，可在游戏自定义部件列表中按名称查找：
1. 彼得罗_前烟囱_OBJ15倍：102件（22个0号、80个701号）。
2. 彼得罗_后烟囱及上层建筑_OBJ15倍：156件（31个0号、125个701号）。
合计258件，均为原生可编辑组合件。各自带同名512×512透明PNG缩略图。

尺寸已经按指定OBJ放大15倍，导入后无需再次放大。
前烟囱约4.696×13.945×7.066米；后组件约8.681×18.020×24.535米（宽×高×长）。
前后导烟帽分别拟合，保留斜切开口、薄壁、内凹烟口、收口、三道窄带和侧管。
后组件包含相连下层平台、后方舱室、两侧围板和承托地板、前侧塔架与支撑、上部平台。
为控制件数，省略细小铆钉、栏杆、梯级和线缆，以及武器、雷达等设备。

拟合检查：筒身水平截面与放大后OBJ的最大轮廓差约0.0845米；
前/后导烟帽表面双向采样最大偏差约0.0876/0.0861米（采样结果，不是所有点的严格上界）。
0号圆弧为原生24点截面；导烟帽采用36段周向拟合，前帽两层、后帽一层。
这是少件数下的曲面近似。预览按701各侧独立法线、0号保守平面法线绘制，未额外全局光顺。

已通过XML、唯一编号、件数、实际尺寸中心、正体积和采样局部折叠检查。
尚未进行游戏内导入验证。本次仅新增CustomParts文件夹，没有修改船舶存档和已有自定义部件。

备份包中的CustomParts目录可用于重新安装：将其中两个同名文件夹复制到游戏CustomParts目录。
recovery包含生成及检查记录。原始大OBJ未重复打包，精确路径、SHA256和变换见source_inventory.json。
'''
(OUT/'使用说明.txt').write_text(readme,encoding='utf-8-sig')
recovery_files=['source_inventory.json','source_colors.json','primitive_fits.json','front_build.json','rear_build.json','validation.json','front_render_manifest.json','rear_render_manifest.json','build.py','validate.py','render_final.py','publish.py','survey.py','components.py','extract_loops.py','building_study.py','sections.py','colors.py','source.npz','components.npz','main_mesh.npz','cowl_paths.json','sections.json','front.na','rear.na']
for name in recovery_files:shutil.copy2(D/name,OUT/'recovery'/name)
tool_dir=OUT/'recovery/native_geometry_tools';tool_dir.mkdir()
for name in ['native_geometry.py','audit_na.py','inspect_custom_part.py']:
    shutil.copy2(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'/name,tool_dir/name)
installation=[]
for mode,b,p in assets:
    target=LIVE/p.parent.name
    shutil.copytree(p.parent,target)
    for f in p.parent.iterdir():assert digest(f)==digest(target/f.name)
    installation.append(dict(name=p.parent.name,target=str(target),parts=b['parts'],files={f.name:digest(f) for f in target.iterdir()},replaced_existing=False))
state=dict(status='Complete; two genuine .napart assets installed',source=source['path'],source_sha256=source['sha256'],scale=15,parts_total=258,installation=installation,ship_saves_modified=False,game_runtime_test=False)
(D/'installation.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8');shutil.copy2(D/'installation.json',OUT/'installation.json')
state_text='''# 完成状态

2026-11-16：本任务已完成。OBJ为用户本次指定的“彼得罗巴甫洛夫斯克 (2)”目录中的整舰文件，原始几何只乘15一次。

正式入口：assets中的前烟囱102件和后烟囱及上层建筑156件，已新增安装到CustomParts。准确路径和hash见installation.json。
两个 .napart 均为root/customPart结构，带同名透明缩略图。source_inventory.json记录输入hash；final_previews及两个render_manifest为正式预览。
validation.json绑定最终 .napart hash，XML/实际边界/正体积/局部Jacobian采样/筒身截面和导烟帽三维距离检查通过。
后舱室两侧围板下方的地板已补齐；先前无地板的候选及preview_front/preview_rear为过期中间稿，不应作为正式交付。

未修改ShipSaves、原OBJ和已有自定义部件。未做游戏内加载验证。
用户若继续修改，先快照当前CustomParts内正式资产，保留其新增手工编辑，不直接重跑旧build.py覆盖。
'''
(D/'STATE.md').write_text(state_text,encoding='utf-8');shutil.copy2(D/'STATE.md',OUT/'recovery/STATE.md')
manifest={str(p.relative_to(OUT)).replace('\\','/'):digest(p) for p in OUT.rglob('*') if p.is_file()}
(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
archive=OUT.with_suffix('.zip')
assert not archive.exists()
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for p in OUT.rglob('*'):
        if p.is_file():z.write(p,p.relative_to(OUT))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name,h in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==h
print(json.dumps(dict(output=str(OUT),zip=str(archive),zip_sha256=digest(archive),zip_bytes=archive.stat().st_size,installed=installation),ensure_ascii=False,indent=2))
