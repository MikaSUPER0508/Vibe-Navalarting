from pathlib import Path
import json
import math
import hashlib
import shutil
import sys
import zipfile

BASE=Path(__file__).resolve().parent
sys.path[:0]=[str(BASE),str(BASE/'_deps')]
import native_core as c
import native_patterns as patterns
from i18n import HELP_ZH,HELP_EN
from PIL import Image,ImageDraw,ImageFont

OUT=BASE.parents[1]/'outputs'/'NavalArt_Native_Toolkit_v1_1'


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    readme=('NavalArt 原生结构工具 1.1\n\n'
            '双击 NavalArt_Native_Toolkit.exe 启动，无需安装 Python。\n'
            '右上角可切换中文 / English；“使用说明”中有完整帮助。\n'
            '取消勾选预览上方“启用预览渲染”可暂停三维和剖面显示；参数与导出仍可使用。\n'
            '拖动预览可旋转，滚轮缩放；圆环同时提供剖面。\n'
            '参数变动后会自动更新。示例位于 Examples 文件夹。\n'
            '内置“素材2式外倾预设”使用同类0号楔形构造。\n\n'
            '椭圆可按a/b或a/e输入；“一同导出外倾/内倾两版”可批量输出。\n'
            '“基准件”页可导入.na/.napart并选择闭合贴合或保形阵列。\n\n'
            'Open NavalArt_Native_Toolkit.exe; no Python installation is needed.\n'
            'Use the top-right language selector for Chinese / English and the Instructions button for full help.\n'
            'Uncheck Render preview to pause the 3D and section previews; parameter calculation and export remain available.\n'
            'Drag the preview to rotate and use the wheel to zoom. Rings also have a radial cross-section.\n'
            'Parameters update the preview automatically. See Examples for sample exports.\n\n'
            '本次已验证 / Verified\n'
            '• 原生0/701实际网格、中心开口、体积、相邻分段接缝。\n'
            '• .na编组、唯一编号和.napart实际尺寸/中心。\n'
            '• 内置说明与中英切换，切换后保留参数。\n'
            '• 打包后的EXE启动、界面和ZIP/PNG导出。\n'
            '• Native meshes, open centers, volume, seams, groups, IDs and custom-part bounds.\n'
            '• Bilingual help, parameter retention and the packaged executable.\n'
            '游戏内加载尚未测试 / In-game loading has not been tested.\n\n'
            +HELP_ZH+'\n\n'+'='*55+'\n\n'+HELP_EN)
    (OUT/'使用说明_Readme.txt').write_text(readme,encoding='utf-8-sig')
    (OUT/'使用说明_中文_English.md').write_text('# 使用说明 / Instructions\n\n'+readme,encoding='utf-8')
    study='''# 构造方法与验证范围

素材1以701编辑外倾段；素材2以0号的高度偏移、楔形及镜像拼出外倾上沿。工具的全0圆环延续这一楔形思路，一般斜率每段用4块楔形，特定斜率可减为2块。混合模式用0号本体和701上沿；全701则每个本体或上沿分段用1件。

素材3包含30件701。按实际外轮廓拟合的半长轴约4.465501 m、半短轴约3.319507 m、离心率约0.668884；工具提供相应预设。没有照用素材文件中与实际几何不符的尺寸头信息。

椭圆参数采用 b=a*sqrt(1-e²)。外轮廓在椭圆上取点，相邻点形成外板。内边界由这些外板沿法线向内偏移厚度，再求相邻偏移线交点得到。因此圆形按半径差取厚度，椭圆按板面法向取厚度，均向内部收取。

倾斜上沿在每个高度按同一偏移距离改变外边界，顶端距离为 H*tan(倾角)，角度相对竖直。相邻板共享同一组边界点，板面保持平面。椭圆上沿是等距偏移曲线，不强制保持底部的离心率。

椭圆四角斜接通常不对称。本版的倾斜椭圆使用701，或0号本体配701上沿。全0号可生成直立椭圆；不把无法可靠表达的倾斜板硬塞进单个0号。

基准件闭合贴合会配对两端截面，并将其统一为公共截面，按圆/椭圆接缝生成701。适用于贯穿整段的围板及楔形截面。保形复制保持原0/701的尺寸和形状，按路径平移、旋转，间距不合适时会有间隙或重叠。曲面0号基准应选择保形复制。

验证使用项目另一个原生网格解码器重读生成XML，检查实际三角面体积、凸性、中心开口、覆盖及重叠、相邻接点、唯一编号、编组保留和组件Size/Center。额外验证了两版批量导出、中英说明切换、参数保留及打包EXE启动。14个示例组件均检查了实际边界。

桌面截图工具在本机超时，未把其结果计作界面截图验证；界面逻辑通过程序内测试验证，实际几何渲染图片另行查看。游戏内导入、材质和物理效果未测试。
'''
    (OUT/'构造方法与验证范围.md').write_text(study,encoding='utf-8')
    source=OUT/'Source'; source.mkdir(exist_ok=True)
    for name in ['main.py','native_core.py','native_patterns.py','native_gui.py','i18n.py']:
        shutil.copy2(BASE/name,source/name)
    (source/'requirements.txt').write_text('Pillow>=12\n',encoding='utf-8')
    (source/'README.txt').write_text('Portable EXE is in the parent folder. To run this source on Windows: install Pillow into a Python with Tk support, then run main.py.\nAll geometry is generated in native_core.py. The original third-party EXEs are not required.\n',encoding='utf-8')
    samples=[
        ('01_外倾_混合0和701',c.make_ring(), 'Outward / mixed: 36 x 0 + 36 x 701'),
        ('02_外倾_全部701',c.make_ring(mode='701'), 'Outward / all 701: 72 parts'),
        ('03_外倾_全部0号',c.make_ring(mode='0'), 'Outward / all type 0: 180 parts'),
        ('04_内倾_混合0和701',c.make_ring(tilt=-25), 'Inward / mixed: 72 parts'),
        ('05_素材2式_0号双楔形',c.make_ring(1.1022,.11042,1,36,.1,math.degrees(math.atan(.11042/.1)),mode='0',radius_reference='body'), 'Reference-2 method / all 0: 108 parts'),
        ('06_直立圆环_0号',c.make_ring(lip_height=0,mode='0'), 'Upright ring / type 0: 36 parts'),
        ('07_端点圆杆_0号',c.make_rods([(0,0,0),(-3,4,0),(-3,5,2)],.04), 'Endpoint rods / type 0: 2 parts'),
        ('08_梯形围板_701',c.make_perimeter(), 'Trapezoid perimeter / 701: 4 parts'),
    ]
    gallery=Image.new('RGB',(1440,1600),'#EAF0F6'); draw=ImageDraw.Draw(gallery)
    font=ImageFont.truetype(r'C:\Windows\Fonts\segoeui.ttf',21)
    titlefont=ImageFont.truetype(r'C:\Windows\Fonts\segoeuib.ttf',32)
    draw.text((35,18),'Native 0 / 701 — actual exported geometry',font=titlefont,fill='#24364B')
    records=[]
    for index,(name,model,label) in enumerate(samples):
        folder=OUT/'Examples'/name; folder.mkdir(parents=True,exist_ok=True)
        cp=c.custom_document(model); (folder/(name+'.napart')).write_bytes(c.xml_bytes(cp))
        (folder/(name+'.na')).write_bytes(c.xml_bytes(c.ship_document(model)))
        thumb=c.thumbnail(model); thumb.save(folder/(name+'.png'))
        (OUT/'Examples'/(name+'.zip')).write_bytes(c.component_zip(model,name))
        col,row=index%2,index//2; x,y=30+col*710,85+row*375
        draw.rounded_rectangle((x,y,x+680,y+350),radius=14,fill='white')
        picture=thumb.resize((325,325)); gallery.paste(picture,(x+175,y+5),picture)
        draw.text((x+18,y+317),label,font=font,fill='#344A63')
        records.append(dict(name=name,parts=len(model.parts),counts=model.counts(),parameters=model.info,bounds=model.bounds()))
    gallery.save(OUT/'Preview_Examples.png')
    a,b=4.465501127,3.319506974; e=math.sqrt(1-(b/a)**2)
    extra=[
        ('09_椭圆外倾_离心率',patterns.make_ellipse(a,eccentricity=e,height=1.2,thickness=.17,segments=30,lip_height=.45,tilt=25,mode='701',radius_reference='body'),'Ellipse / outward / e=0.668884'),
        ('10_椭圆内倾_离心率',patterns.make_ellipse(a,eccentricity=e,height=1.2,thickness=.17,segments=30,lip_height=.45,tilt=-25,mode='701',radius_reference='body'),'Ellipse / inward / e=0.668884'),
        ('11_椭圆直立_0和701',patterns.make_ellipse(a,minor=b,height=1.2,thickness=.17,segments=30,lip_height=0,mode='mixed'),'Ellipse / upright / type 0 body'),
        ('12_素材3尺寸_椭圆直立',patterns.make_ellipse(a,minor=b,height=14.626501,thickness=.17,segments=30,lip_height=0,mode='701'),'Reference-3 dimensions / 30 x 701'),
        ('13_0号基准_贴合椭圆701',patterns.make_template_pattern(BASE/'inputs/reference_2.napart',major=a,minor=b,segments=30,method='fit',part_index=0),'Type 0 template / closed 701 sweep'),
        ('14_0号基准_保形椭圆0号',patterns.make_template_pattern(BASE/'inputs/reference_2.napart',major=a,minor=b,segments=30,method='copy',part_index=0),'Type 0 template / rigid array (gaps)'),
    ]
    ellipsegallery=Image.new('RGB',(1440,1220),'#EAF0F6'); edraw=ImageDraw.Draw(ellipsegallery)
    edraw.text((35,18),'Ellipses & imported templates — actual geometry',font=titlefont,fill='#24364B')
    for index,(name,model,label) in enumerate(extra):
        folder=OUT/'Examples'/name; folder.mkdir(parents=True,exist_ok=True)
        (folder/(name+'.na')).write_bytes(c.xml_bytes(c.ship_document(model)))
        (folder/(name+'.napart')).write_bytes(c.xml_bytes(c.custom_document(model)))
        image=c.thumbnail(model); image.save(folder/(name+'.png'))
        x=30+(index%2)*710; y=85+(index//2)*375
        edraw.rounded_rectangle((x,y,x+680,y+350),radius=14,fill='white'); picture=image.resize((325,325)); ellipsegallery.paste(picture,(x+175,y+5),picture)
        edraw.text((x+18,y+317),label,font=font,fill='#344A63')
        records.append(dict(name=name,parts=len(model.parts),counts=model.counts(),parameters=model.info,bounds=model.bounds()))
    ellipsegallery.save(OUT/'Preview_Ellipse_Templates.png')
    hero=Image.new('RGB',(1440,450),'#EAF0F6'); hdraw=ImageDraw.Draw(hero)
    hdraw.text((35,15),'Ellipse — outward / inward',font=titlefont,fill='#24364B')
    for index,(_,model,label) in enumerate(extra[:2]):
        x=30+index*710; hdraw.rounded_rectangle((x,70,x+680,430),radius=14,fill='white')
        picture=c.thumbnail(model).resize((350,350)); hero.paste(picture,(x+165,75),picture)
        hdraw.text((x+20,395),label,font=font,fill='#344A63')
    hero.save(OUT/'Preview_Ellipse_Outward_Inward.png')
    (OUT/'Examples'/'示例参数_Example_parameters.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    proof=OUT/'Validation'; proof.mkdir(exist_ok=True)
    shutil.copy2(BASE/'validation.json',proof/'geometry_and_ui.json')
    shutil.copy2(BASE/'packaged_smoke'/'smoke_report.json',proof/'packaged_exe.json')
    shutil.copy2(BASE/'patterns_validation.json',proof/'ellipse_and_templates.json')
    shutil.copy2(BASE/'batch_export_validation.json',proof/'outward_inward_batch.json')
    shutil.copy2(BASE/'preview_toggle_validation.json',proof/'preview_render_toggle.json')
    manifest=[]
    for path in sorted(OUT.rglob('*')):
        if path.is_file() and path.name!='manifest.json':
            manifest.append(dict(path=str(path.relative_to(OUT)),bytes=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    (OUT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    archive=OUT.with_suffix('.zip')
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for path in sorted(OUT.rglob('*')):
            if path.is_file(): z.write(path,str(Path(OUT.name)/path.relative_to(OUT)))
    print(json.dumps(dict(output=str(OUT),archive=str(archive),archive_bytes=archive.stat().st_size,examples=len(records),example_counts=[r['counts'] for r in records]),ensure_ascii=False,indent=2))


if __name__=='__main__': main()
