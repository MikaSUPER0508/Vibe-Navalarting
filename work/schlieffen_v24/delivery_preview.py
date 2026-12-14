"""Render local same-camera OBJ and native-save comparisons."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
WORK = HERE.parent
sys.path[:0] = [str(WORK / 'schlieffen_v4'),
                str(Path.home() / '.codex/skills/navalart-native-shipwright/scripts')]
from delivery import raster
from native_geometry import mesh, rotation


def load_scene(path):
    wanted = ET.parse(path).findall('ship/part')
    kinds = {p.get('id') for p in wanted}
    stock = {}
    for file in (HERE/'upper/stock.npz', HERE/'funnels/stock.npz', HERE/'crane/stock.npz',
                 WORK/'schlieffen_v17_upper/stock.npz', WORK/'工作07_5000/funnels/stock.npz'):
        with np.load(file) as archive:
            for code in kinds.intersection(archive.files) - stock.keys():
                stock[code] = archive[code]
    for file in (WORK/'工作07_5000/funnels').glob('stock*.npy'):
        code = file.stem[5:]
        if code in kinds and code not in stock:
            stock[code] = np.load(file)
    triangles, colors, ids = [], [], []
    missing = Counter()
    for part in wanted:
        code = part.get('id')
        model = mesh(part)
        if model is not None:
            v, f = model
            geom = v[f]
        elif code in stock:
            def vec(name):
                return np.array([float(part.find(name).get(k)) for k in 'xyz'])
            geom = (stock[code] * vec('scale')) @ rotation(part.find('rotation')).T + vec('position')
        else:
            missing[code] += 1
            continue
        h = part.find('color').get('hex')
        rgb = [int(h[a:a+2], 16) for a in (0,2,4)]
        triangles.append(geom)
        colors.append(np.tile(rgb, (len(geom), 1)))
        ids.append(np.full(len(geom), int(part.get('instanceId'))))
    assert not missing, missing
    return np.concatenate(triangles), np.concatenate(colors), np.concatenate(ids), len(wanted)


def render(path, dest):
    triangles, colors, ids, instance_count = load_scene(path)
    with np.load(WORK/'schlieffen_v17_upper/reference.npz') as library:
        ref = np.concatenate([library[k] for k in library.files])
    refcol = np.tile([125,137,144], (len(ref),1))
    panels = [
        ('舰艏折线与船侧平台', [0, 5.7, 94.9], [.95, .16, .12], 13., (76,114,-2,13)),
        ('舰艉白标过渡', [0, 3.7,-116.3], [-1, .22, -.11], 20., (-128,-104,-1,9)),
        ('左舷舰桥、廊桥与塔楼', [0,19.8,31.6], [-1, .34, .27], 10.3, (17,48,7,32)),
        ('右舷前部楼梯与梯口', [3.2,12.7,27.6], [1, .28, .41], 20., (18,38,7.2,18.9)),
        ('前烟囱口沿、支架与平台', [0,21.2,12.25], [1,.48,.23], 25., (4,20,16,27)),
        ('后烟囱及两舷吊机', [0,15.3,-9.1], [-.5,.82,-.28], 12., (-21,5,7.8,25.5)),
    ]
    candidate_hash = sha256(path.read_bytes()).hexdigest()
    img = Image.new('RGB', (1240, 100 + len(panels)*305), '#10202b')
    draw = ImageDraw.Draw(img)
    face = 'C:/Windows/Fonts/msyh.ttc'
    title, font, small = [ImageFont.truetype(face, size) for size in (27,18,15)]
    draw.text((24,12), '施里芬 V24  /  局部几何对照', font=title, fill='white')
    draw.text((25,65), '原始 OBJ', font=font, fill='#99dad7')
    draw.text((635,65), 'NavalArt 存档回读', font=font, fill='#f4c28c')
    draw.text((918,23), candidate_hash[:20], font=small, fill='#a3acb0')
    for row, (name, center, view, scale, clip) in enumerate(panels):
        y = 100 + row*305
        draw.text((25,y), name, font=font, fill='#f0f2f2')
        for index, (t,c) in enumerate(((ref,refcol),(triangles,colors))):
            zmin,zmax,ymin,ymax = clip
            show = (t[:,:,2].max(1) >= zmin) & (t[:,:,2].min(1) <= zmax)
            show &= (t[:,:,1].max(1) >= ymin) & (t[:,:,1].min(1) <= ymax)
            # A side view of the stairs is easier to read without the far-side gallery behind it.
            if row == 3:
                show &= t[:,:,0].max(1) > 0
            tile = raster(t[show],c[show],np.array(center),view,[0.,0.,-1.],(598,264),scale)
            img.paste(tile, (24+610*index,y+32))
    img.save(dest)
    report = dict(ship_sha256=candidate_hash, preview_sha256=sha256(dest.read_bytes()).hexdigest(),
                  native_parts_rendered=instance_count, missing_prefabs={}, native_triangles=len(triangles),
                  reference_triangles=len(ref), source_scale=15, views=[p[0] for p in panels],
                  rendering='Offline mesh geometry and base colors. No engine materials or game-state effects.')
    dest.with_suffix('.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(instance_count, len(triangles), dest)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('model', type=Path)
    ap.add_argument('image', type=Path)
    args = ap.parse_args()
    render(args.model, args.image)
