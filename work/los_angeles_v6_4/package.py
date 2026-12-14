from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os
import shutil
import tempfile

from PIL import Image, ImageDraw, ImageFont


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[1]
NAME = 'Los_Angeles_I_V6_4_Dive_Trim.na'
SOURCE = Path('E:/海军素材/模型/洛杉矶I/洛杉矶I.obj')
SAVES = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves'
DEST = WORKSPACE / 'outputs/Los_Angeles_I_V6_4'
INPUT_LIVE = SAVES / 'Los_Angeles_I_V6_3_Aligned_Marks.na'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def comparison(target):
    canvas = Image.new('RGB', (1330, 820), '#e8edf0')
    draw = ImageDraw.Draw(canvas)
    font = 'C:/Windows/Fonts/msyh.ttc'
    title = ImageFont.truetype(font, 35)
    label = ImageFont.truetype(font, 22)
    caption = ImageFont.truetype(font, 17)
    draw.text((36, 22), '洛杉矶 I V6.4 吃水标尺', fill='#18262f', font=title)
    draw.text((36, 72), '原模型按 68.81 倍对齐。两舷分别取样并贴合原生艇壳。', fill='#3b535f', font=caption)
    panels = (('bow', -1, '左舷艇艏'), ('bow', 1, '右舷艇艏'), ('stern', -1, '左舷艉舵'), ('stern', 1, '右舷艉舵'))
    for i, (region, side, name) in enumerate(panels):
        x = 37 + 324 * i
        draw.text((x, 118), name, fill='#18262f', font=label)
        for j, (suffix, heading) in enumerate((('', 'OBJ 纹理'), ('_new', 'V6.4 存档'))):
            left = x + 148 * j
            draw.text((left, 157), heading, fill='#3b535f', font=caption)
            pic = Image.open(HERE / f'{region}_{side:+}{suffix}.png').convert('RGB')
            crop = (211, 63, 445, 1347) if region == 'bow' else (209, 63, 441, 908)
            pic = pic.crop(crop)
            pic.thumbnail((133, 586), Image.Resampling.LANCZOS)
            canvas.paste(pic, (left + (133 - pic.width) // 2, 188))
    canvas.save(target)


def install(candidate, target, expected):
    assert digest(INPUT_LIVE) == expected, f'Original changed: {INPUT_LIVE}'
    if target.exists():
        assert digest(target) == digest(candidate), f'Existing target differs: {target}'
        return
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix='Los_Angeles_I_', suffix='.tmp', delete=False) as handle:
        staged = Path(handle.name)
        handle.write(candidate.read_bytes())
    try:
        assert digest(staged) == digest(candidate)
        # On Windows rename fails if another writer has created the destination.
        os.rename(staged, target)
    finally:
        staged.unlink(missing_ok=True)
    assert digest(target) == digest(candidate)


def main():
    checks = json.loads((HERE / 'verification.json').read_text(encoding='utf-8'))
    assert checks['source_sha256'] == digest(SOURCE) and checks['sha256'] == digest(HERE / NAME)
    assert checks['physics']['game_trial'] is False
    DEST.mkdir(parents=True, exist_ok=True)
    preview = DEST / 'Draft_Marks.png'
    comparison(preview)
    for name in ('潜航操作说明.md', 'verification.json'):
        shutil.copyfile(HERE / name, DEST / name)
    install(HERE / NAME, SAVES / NAME, checks['input_sha256'])
    payload = {NAME: SAVES / NAME, 'Draft_Marks.png': preview,
               'Original/input_with_red_marker.na': HERE / 'input_with_red_marker.na'}
    for name in ('潜航操作说明.md', 'verification.json', 'native_inventory.json'):
        payload[name] = HERE / name
    for name in ('inspect_reference.py', 'skin_marks.py', 'tune.py', 'check_physics.py', 'package.py'):
        payload[f'Build/{name}'] = HERE / name
    manifest = {
        'installed_save': str(SAVES / NAME), 'source_save': str(INPUT_LIVE), 'source_obj': str(SOURCE),
        'source_obj_hash': digest(SOURCE), 'source_texture_hash': digest(SOURCE.parent / 'textures/usn_ssn_los_angeles_tx.jpg'),
        'source_scale': 68.81, 'source_axes': 'X right, Y up, Z bow, no translation',
        'parts': checks['output_parts'], 'runtime_trial': False,
        'rebuild': 'Run inspect_reference.py, tune.py, then check_physics.py from the historical new-chat-2 directory. The scripts reuse the original project native geometry, glyph meshes and stock prefab records.',
        'members': {name: digest(p) for name, p in payload.items()},
    }
    bundle = DEST / 'Los_Angeles_I_V6_4_Delivery.zip'
    with ZipFile(bundle, 'w', compression=ZIP_DEFLATED, compresslevel=7) as archive:
        for name, p in payload.items():
            archive.write(p, name)
        archive.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    with ZipFile(bundle) as archive:
        assert archive.testzip() is None
        assert all(sha256(archive.read(name)).hexdigest() == value for name, value in manifest['members'].items())
    print(str(SAVES / NAME), digest(SAVES / NAME), sep='\n')
    print(bundle, digest(bundle), sep='\n')


if __name__ == '__main__':
    main()
