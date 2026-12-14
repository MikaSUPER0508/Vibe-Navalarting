from pathlib import Path
import sys,json,hashlib,shutil,zipfile,os
D=Path(__file__).resolve().parent;S=D.parent/'petro_funnels_20261116'
sys.path.insert(0,str(S/'_deps'))
from PIL import Image
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
B=json.loads((D/'build_manifest.json').read_text(encoding='utf-8'));V=json.loads((D/'validation.json').read_text(encoding='utf-8'));I=json.loads((D/'input_source.json').read_text(encoding='utf-8'));TM=json.loads((D/'thumbnail_manifest.json').read_text(encoding='utf-8'))
assert V['passed'] and digest(B['candidate'])==B['sha256']==V['candidate_sha256']
assert digest(I['path'])==I['sha256']==digest(D/'input.na'),'V10 changed; rebase before publishing'
custom=Path(B['custom_part']);thumb=custom.with_suffix('.png')
assert digest(custom)==B['custom_sha256']==V['custom_part']['sha256']==TM['custom_sha256']
im=Image.open(thumb);assert im.mode=='RGBA' and im.size==(512,512) and im.getextrema()[3]==(0,255)
for prefix,path in [('upper',D/'upper_only.na'),('ship',Path(B['candidate']))]:
    manifest=json.loads((D/'final_previews'/(prefix+'_render.json')).read_text(encoding='utf-8'));assert digest(path)==manifest['sha256']
    for view in manifest['views']:assert Path(view['file']).is_file()
LIVE=Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt'
shiptarget=LIVE/'ShipSaves/V11_Upper_Structure_Blank.na';customtarget=LIVE/'CustomParts'/custom.parent.name
assert not shiptarget.exists(),'New save name already exists'
assert not customtarget.exists(),'New custom part name already exists'
OUT=D.parent.parent/'outputs/Petropavlovsk_V11_Full_Superstructure_20261116'
assert not OUT.exists();OUT.mkdir(parents=True)
(OUT/'before').mkdir();(OUT/'recovery').mkdir();shutil.copy2(D/'input.na',OUT/'before/V10_Bow_Stars.na')
shutil.copy2(B['candidate'],OUT/shiptarget.name);shutil.copytree(custom.parent,OUT/'CustomParts'/custom.parent.name);shutil.copytree(D/'final_previews',OUT/'预览')
readme=f'''彼得罗巴甫洛夫斯克 V11：完整上层建筑毛胚

基于用户本次指定的 V10_Bow_Stars.na，使用彼得罗巴甫洛夫斯克 (2) 目录下整舰 OBJ ×15。

已新增安装：
• ShipSaves/V11_Upper_Structure_Blank.na：完整船，{B['total_ship_parts']}件。
• CustomParts/彼得罗_完整上层建筑毛胚_V11：整套原生可编辑上层建筑，{B['new_parts']}件，带512×512透明缩略图。
原始V10和原有自定义部件均未覆盖。before目录另有精确的V10输入备份。

内容：低层甲板室、前舰桥逐层建筑、前后两个开放烟口烟囱、后部舱室和塔架、后部小平台三脚支撑、主桅与各级平台。
14个标高铺设完整金属地板；13个标高制作内收围板，留主要通行缺口。
地板厚0.05米。常规围板厚0.10米，桅杆平台围板厚0.075米；按层采用约0.85～1.35米高度。
颜色沿用V10：主体/围板81919A，地板687C88。
实际组合件尺寸约18.276×36.340×69.000米（宽×高×长），无需再放大15倍。

编组保持十组：4选上层建筑，5选烟囱，9选整套上层建筑毛胚。
V10范围外2577件保持原XML字段与所属编组，包含船体、主甲板、栏杆、推进/舵和设备。
本次替换旧上层建筑/烟囱419件，生成1061件；完整船实际总数3638件。

毛胚采用各楼层截面与平台外轮廓建造，部分平台地板按外轮廓补齐。
窗框、舱门、楼梯踏步、细小管线和装饰不逐一制作；设备不随独立组合件打包，完整船保留原设备。
少量斜面/围板以分段或直立板近似；本次为毛胚，并非对OBJ所有细节逐点复制。
一根原主桅根部向下隐蔽延长0.03米以贴合新地板，桅顶及水平位置不变。

检查通过：输入/候选hash、保护零件和编组、XML与唯一编号、真实零件尺寸、正体积、701局部折叠采样、各层地板覆盖与围板脚部落地。
离线预览仅显示0/701基础色，26个原生/模组设备未绘制，但这些零件仍完整保留在完整船文件中。
尚未进行游戏内加载验证。

恢复：完整船复制到ShipSaves，自定义组合件的同名文件夹复制到CustomParts。
recovery包含构造代码、源变换、验证报告及所需输入缓存；已安装文件的准确hash见installation.json。
'''
(OUT/'使用说明.txt').write_text(readme,encoding='utf-8-sig')
for name in ['inventory.py','survey_architecture.py','geometry.py','build.py','validate.py','render_thumbnail.py','publish.py','input_source.json','input_inventory.json','build_manifest.json','validation.json','views_upper.json','views_ship.json','thumbnail_manifest.json','upper_only.na','architecture_sections.json','floor_sources.json']:
    shutil.copy2(D/name,OUT/'recovery'/name)
ref=OUT/'recovery/reference_inputs';ref.mkdir()
for name in ['source.npz','components.npz','source_inventory.json','front_build.json','rear_build.json']:
    shutil.copy2(S/name,ref/name)
for mode in ['front','rear']:
    data=json.loads((S/(mode+'_build.json')).read_text(encoding='utf-8'));p=Path(data['path']);shutil.copy2(p,ref/(mode+'_funnel_source.napart'))
tools=OUT/'recovery/native_tools';tools.mkdir()
for name in ['native_geometry.py','audit_na.py','inspect_custom_part.py','render_na.py']:
    shutil.copy2(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'/name,tools/name)

# Both targets are new names: exclusive file creation and copytree refuse to overwrite an existing asset.
assert digest(I['path'])==I['sha256'],'V10 changed before installation'
with shiptarget.open('xb') as f:
    f.write(Path(B['candidate']).read_bytes());f.flush();os.fsync(f.fileno())
shutil.copytree(custom.parent,customtarget)
assert digest(shiptarget)==B['sha256']
for p in custom.parent.iterdir():assert digest(p)==digest(customtarget/p.name)
install=dict(status='complete',source=str(I['path']),source_sha256=I['sha256'],source_remains_unchanged=digest(I['path'])==I['sha256'],ship=dict(path=str(shiptarget),sha256=digest(shiptarget),parts=B['total_ship_parts']),custom_part=dict(path=str(customtarget/custom.name),sha256=digest(customtarget/custom.name),parts=B['new_parts'],thumbnail_sha256=digest(customtarget/thumb.name)),replaced_existing_files=False,game_runtime_test=False)
(D/'installation.json').write_text(json.dumps(install,ensure_ascii=False,indent=2),encoding='utf-8');shutil.copy2(D/'installation.json',OUT/'installation.json')
state=f'''# V11 完整上层建筑毛胚：完成

精确底稿：用户本次指定的ShipSaves/V10_Bow_Stars.na，起点hash {I['sha256']}。
OBJ：彼得罗巴甫洛夫斯克 (2)/彼得罗巴甫洛夫斯克.obj，×15一次；hash见build_manifest.json。

正式交付：{shiptarget}，3638件；{customtarget/custom.name}，1061件。
两项均为新文件/目录，V10未覆盖。installation.json记录已安装hash，validation.json绑定最终候选与组合件hash。
原船2577件完全保留，旧上层/烟囱419件在新版本中替换。4/5/9组为建筑/烟囱/全部上层。
14层标高地板、13层标高围板；后部小平台实际三脚杆支撑已补全。前桅支撑末端已接入主桅；1829原桅根隐蔽延长30mm。
负体积、内部Jacobian折叠、大异常凹面、无支撑围板脚检查均通过。平台包络补齐与层间直立毛胚为已说明近似。
final_previews/upper_render.json、ship_render.json及thumbnail_manifest.json为正式图像凭据；preview目录为过期草稿。

未做游戏内加载验证。新存档保留模组设备，基础色离线预览省略26件不支持的设备。
若继续编辑，先读并快照安装后的当前V11或自定义组合件，合入用户后续修改；不要直接以旧V10重建覆盖。
'''
(D/'STATE.md').write_text(state,encoding='utf-8');shutil.copy2(D/'STATE.md',OUT/'recovery/STATE.md')
manifest={str(p.relative_to(OUT)).replace('\\','/'):digest(p) for p in OUT.rglob('*') if p.is_file()};(OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
archive=OUT.with_suffix('.zip');assert not archive.exists()
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=7) as z:
    for p in OUT.rglob('*'):
        if p.is_file():z.write(p,p.relative_to(OUT))
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    for name,h in manifest.items():assert hashlib.sha256(z.read(name)).hexdigest()==h
print(json.dumps(dict(installed=install,archive=str(archive),archive_bytes=archive.stat().st_size,archive_sha256=digest(archive)),ensure_ascii=False,indent=2))
