from pathlib import Path
import hashlib
import json
import shutil
import zipfile

D=Path(__file__).resolve().parent
OUT=D.parents[1]/'OUTPUT'
FILES=['Grozovoi_V3.na','Grozovoi_V2_Marked_Input.na','Grozovoi_V3_Verification.json',
       'Grozovoi_V3_Comparison.png','Grozovoi_V3_1669_Evaluated_Mesh.txt',
       'build_v3.py','validate_v3.py','review_v3.py']

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    shutil.copy2(D/'Grozovoi_V3_1669_evaluated_mesh.txt',OUT/'Grozovoi_V3_1669_Evaluated_Mesh.txt')
    shutil.copy2(D/'build_v3.py',OUT/'build_v3.py')
    shutil.copy2(D/'validate_v3.py',OUT/'validate_v3.py')
    shutil.copy2(D/'review_v3.py',OUT/'review_v3.py')
    shutil.copy2(D/'v3_review.png',OUT/'Grozovoi_V3_Comparison.png')
    v=json.loads((OUT/'Grozovoi_V3_Verification.json').read_text(encoding='utf-8'))
    readme='''# 雷暴 V3\n\n模型从用户标色的 V2 存档续作。标记区外保留原零件，绿色挡板下缘按甲板截面重做，左右舷各加三段小翻边。蓝色 8 个原始区段拆为 16 个原跨段、共 32 件，原节点共边，实测接缝最大误差为 0 m。艏部使用 1669 原生船体连续放样，艉部沿原尾封口与舵系接合边放样。锚改由左右两对原版 893 锚干与 894 锚冠组成。\n\n模型共 752 件，保留原上层建筑和双烟囱后共 1,195 件。701 朝艏、正体积及编组覆盖检查通过。两根原轴及新艏艉 1669 均通过本机 NavalArt 格式解析和曲面求值。OBJ 截面抽查见验收报告和对照图。尚未在游戏内执行完整载入检查。\n'''
    (OUT/'README_V3.md').write_text(readme,encoding='utf-8')
    members=FILES+['README_V3.md']
    archive=OUT/'Grozovoi_V3_Delivery.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for name in members:z.write(OUT/name,arcname=name)
    with zipfile.ZipFile(archive) as z:
        bad=z.testzip()
        if bad:raise ValueError(f'Archive CRC failed at {bad}')
    delivery={'archive':archive.name,'archive_sha256':sha(archive),
              'model_sha256':sha(OUT/'Grozovoi_V3.na'),
              'verification_sha256':sha(OUT/'Grozovoi_V3_Verification.json'),
              'members':{name:sha(OUT/name) for name in members},'crc_passed':True,
              'verification_passed':v['passed'],'parts':v['parts'],
              'combined_parts':v['combined_with_upper_and_funnels']}
    (OUT/'Grozovoi_V3_Delivery.json').write_text(json.dumps(delivery,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(delivery,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
