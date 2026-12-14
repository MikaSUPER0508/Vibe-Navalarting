from pathlib import Path
import hashlib
import json
import shutil
import zipfile

D = Path(__file__).resolve().parent
OUT = D.parents[1] / 'OUTPUT'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    verification = json.loads((OUT / 'Grozovoi_V4_Verification.json').read_text(encoding='utf-8'))
    shutil.copy2(D / 'build_v4.json', OUT / 'Grozovoi_V4_Build.json')
    shutil.copy2(D / 'v4_review.png', OUT / 'Grozovoi_V4_Comparison.png')
    for name in ('build_v4.py', 'validate_v4.py', 'review_v4.py', 'package_v4.py'):
        shutil.copy2(D / name, OUT / name)

    readme = (
        '# 雷暴 V4\n\n'
        'V4 保留 V3 已修正的绿色挡板过渡、蓝色加密分段和 893/894 原生锚。艏部、'
        '艉部外壳、艉部甲板和锚窝衬面改用 V1 中经过验证的 701 原生分段，艏部黄色标记区的'
        '外壳和甲板也一并恢复。艉部补入 '
        f"{verification['added_v1_701']['Stern Hull']} 件船壳段与 "
        f"{verification['added_v1_701']['Aft Deck']} 件甲板段，接回 `Z=-52 m` 的现有船体。"
        '两根推进轴使用 V1 的六段 0 号圆截面件，未保留 1669。\n\n'
        f"船体文件共 {verification['parts']} 件，与原上层建筑和烟囱组合后共 "
        f"{verification['combined_with_upper_and_funnels']} 件。艉部抽查 "
        f"{len(verification['aft_section_checks'])} 个纵向截面，艉段与保留船体接缝最大误差 "
        f"{verification['aft_join_at_z_minus_52_gap_m'] * 1000:.4f} mm。所有 701 件的 ABCD 面朝艏，"
        '蓝色分段接缝、锚件类型及轴段接缝通过离线检查。\n\n'
        '未进行游戏内完整载入验证。\n'
    )
    (OUT / 'README_V4.md').write_text(readme, encoding='utf-8')

    members = [
        'Grozovoi_V4.na',
        'Grozovoi_V4_Verification.json',
        'Grozovoi_V4_Build.json',
        'Grozovoi_V4_Comparison.png',
        'README_V4.md',
        'Grozovoi_V1_Baseline.na',
        'Grozovoi_V2_Marked_Input.na',
        'Grozovoi_V3.na',
        'build_v4.py',
        'validate_v4.py',
        'review_v4.py',
        'package_v4.py',
    ]
    archive = OUT / 'Grozovoi_V4_Delivery.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as output:
        for name in members:
            output.write(OUT / name, arcname=name)
    with zipfile.ZipFile(archive) as check:
        bad_member = check.testzip()
        if bad_member:
            raise ValueError(f'ZIP CRC failed for {bad_member}')
        if check.read('Grozovoi_V4.na') != (OUT / 'Grozovoi_V4.na').read_bytes():
            raise ValueError('The archived model differs from the reviewed model')

    manifest = {
        'archive': archive.name,
        'archive_sha256': digest(archive),
        'model_sha256': digest(OUT / 'Grozovoi_V4.na'),
        'verification_sha256': digest(OUT / 'Grozovoi_V4_Verification.json'),
        'members': {name: digest(OUT / name) for name in members},
        'crc_passed': True,
        'verification_passed': verification['passed'],
        'parts': verification['parts'],
        'combined_parts': verification['combined_with_upper_and_funnels'],
        'remaining_1669_parts': verification['remaining_1669_parts'],
    }
    (OUT / 'Grozovoi_V4_Delivery.json').write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
