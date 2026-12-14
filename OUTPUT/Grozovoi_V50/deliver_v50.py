from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os

from build_v50 import BASE, B, D, LIVE, MARKED, MODEL, SHA, TRACKS, digest, group_ids, np, obj, previous, read, write_json
from render_v39 import FONT, Image, ImageDraw, ImageFont, render

IMAGE = D / 'Grozovoi_V50_Deck_Guides.png'
BG = '#E7EEF4'
INK = '#173547'


def save_scene(parts, assets):
    triangles, paint = [], []
    for part in parts.values():
        code = part.get('id')
        if part.get('isCustomPart') == 'true' or code not in assets.keys() | {'0', '701'}:
            continue
        p = B.xyz(part, 'position')
        if not (-65 < p[2] < 3 and p[1] > 1.6 and p[1] < 11):
            continue
        v, f = B.world_mesh(part, assets)
        if v[:, 2].min() > -7.5 or v[:, 2].max() < -50 or v[:, 1].max() < 3.22:
            continue
        s = part.find('color').get('hex')
        triangles.extend(v[f])
        paint.extend([[int(s[j:j+2], 16) for j in (0, 2, 4)]] * len(f))
    return np.array(triangles), np.array(paint)


def source_scene(raw):
    parts = previous.previous.split(raw['midback_99'])
    track_ids = {i for _, i in TRACKS}
    hull = parts[7]
    n = np.cross(hull[:, 1] - hull[:, 0], hull[:, 2] - hull[:, 0])
    wood = (np.abs(n[:, 1]) > .80*np.linalg.norm(n, axis=1)) & (hull[:, :, 1].min(1) > 3.39)
    other = np.concatenate([p for i, p in enumerate(parts) if i not in track_ids | {7}
                            and p[:, :, 1].max() > 3.42 and p[:, :, 1].min() < 4.4])
    tracks = np.concatenate([parts[i] for i in sorted(track_ids)])
    t = np.r_[hull, other, tracks]
    c = np.r_[np.where(wood[:, None], [105, 78, 64], [72, 93, 105]),
              np.tile([92, 110, 124], (len(other), 1)),
              np.tile([54, 75, 91], (len(tracks), 1))]
    return t, c


def local_view(scene, center, spans, eye, size):
    t, c = scene
    direction = np.asarray(eye, float)
    direction /= np.linalg.norm(direction)
    right = np.cross([0., 1., 0.], direction)
    right /= np.linalg.norm(right)
    up = np.cross(direction, right)
    p = t - center
    a, b = [p @ axis for axis in (right, up)]
    keep = ((a.min(1) < spans[0]/2) & (a.max(1) > -spans[0]/2) &
            (b.min(1) < spans[1]/2) & (b.max(1) > -spans[1]/2))
    img = render((t[keep], c[keep]), eye, np.array(center), spans, tuple(2*i for i in size))
    return img.resize(size, Image.Resampling.LANCZOS)


def preview():
    assets = previous.previous.mesh_assets()
    old = save_scene(read(BASE)[2], assets)
    _, ship, parts = read(MODEL)
    v50 = save_scene(parts, assets)
    ids = group_ids(ship)['Deck'] + list(MARKED) + list(set(parts) - set(read(BASE)[2]))
    detail = save_scene({i: parts[i] for i in ids}, assets)
    src = source_scene(obj())
    sheet = Image.new('RGB', (1310, 1580), BG)
    pen = ImageDraw.Draw(sheet)
    pen.text((15, 9), '雷暴 V50　四条甲板导轨前段', font=ImageFont.truetype(FONT, 29), fill=INK)
    for j, (name, scene) in enumerate((('手改 V49  ·  红标处止于分界', old),
                                       ('V50  ·  接齐四条导轨', v50),
                                       ('雷暴 OBJ ×15  ·  舰体中段参照', src))):
        y = 55 + 396*j
        pen.text((15, y), name, font=ImageFont.truetype(FONT, 21), fill=INK)
        sheet.paste(local_view(scene, [0, 3.56, -27.40], (42., 11.86),
                               (-.12, 1, 0), (1280, 362)), (15, y+28))
    for j, (name, x, z) in enumerate((('右舷接缝近景', 4.80, -45.4995),
                                     ('左舷前端近景 · 甲板及导轨', -4.80, -9.23))):
        px = 15 + j*645
        y = 1250
        pen.text((px, y), name, font=ImageFont.truetype(FONT, 21), fill=INK)
        sheet.paste(local_view(detail, [x, 3.57, z], (2.15, 1.03),
                               (-.22, 1, -.40), (635, 300)), (px, y+27))
    sheet.save(IMAGE, optimize=True)
    write_json(D / 'Preview.json', {'sha256': digest(MODEL), 'image_sha256': digest(IMAGE)})


def publish():
    paths = [D / 'Verification.json', D / 'Preview.json']
    check, view = [json.loads(f.read_text(encoding='utf-8')) for f in paths]
    assert digest(LIVE) == digest(BASE) == SHA == check['input_sha256']
    assert digest(MODEL) == check['sha256'] == view['sha256']
    assert digest(IMAGE) == view['image_sha256']
    target = LIVE.with_name(MODEL.name)
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent, prefix='.Grozovoi_V50_',
                                suffix='.tmp', delete=False) as file:
            temp = Path(file.name)
            file.write(MODEL.read_bytes())
            file.flush()
            os.fsync(file.fileno())
        try:
            assert digest(LIVE) == SHA and digest(temp) == check['sha256']
            temp.rename(target)
        finally:
            temp.unlink(missing_ok=True)
    assert digest(target) == check['sha256']
    receipt = D / 'Installation.json'
    write_json(receipt, {'target': str(target), 'sha256': check['sha256'], 'input_path': str(LIVE),
                         'input_sha256': SHA, 'parts': check['parts'], 'game_load_checked': False})
    archive = D / 'Grozovoi_V50_Delivery.zip'
    members = [MODEL, BASE, IMAGE, *paths, receipt, D / 'Construction.json',
               D / 'build_v50.py', D / 'deliver_v50.py']
    with ZipFile(archive, 'w', ZIP_DEFLATED, compresslevel=8) as z:
        for f in members:
            z.write(f, f.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None and all(z.read(f.name) == f.read_bytes() for f in members)
    print(target, check['sha256'], digest(archive))


if __name__ == '__main__':
    import sys
    (preview if '--preview' in sys.argv else publish)()
