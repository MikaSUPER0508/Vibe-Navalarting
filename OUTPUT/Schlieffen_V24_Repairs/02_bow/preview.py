from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw

from survey import HERE, parts, mesh
sys.path.insert(0, str(HERE.parents[2] / 'work/schlieffen_v4'))
from survey import __file__ as check_import
sys.modules.pop('survey')
from survey import read_obj
from delivery import raster


def native(path, zmin, zmax, field):
    s, _ = parts(path)
    t, colors = [], []
    for p in s.findall('part'):
        m = mesh(p)
        if m is None:
            continue
        v, f = m
        if v[:, 2].max() < zmin or v[:, 2].min() > zmax or v[:,1].max() < field:
            continue
        color = p.find('color').get('hex')
        color = [int(color[k:k+2], 16) for k in (0,2,4)]
        t.extend(v[f])
        colors.extend([color]*len(f))
    return np.array(t), np.array(colors)


def source():
    v, objects = read_obj(HERE.parent / 'reference.obj')
    t = np.concatenate([v[f] for (o, m), f in objects.items() if o.startswith('gsb038_schlieffen_1944_bow')])
    return t[(t[:,2,2] > -100)]


def crop(t, c, z, y=8.4):
    hit = (t[:,:,1].max(1)>y)&(t[:,:,2].max(1)>z)
    return t[hit], c[hit]


if __name__ == '__main__':
    src = source()
    obj = crop(src, np.tile([119,132,140],(len(src),1)), 141.2)
    candidate = HERE / 'branch.na'
    cases = [('OBJ', obj, 142.5), ('V24', native(HERE.parent/'input.na', 141.2, 146, 8.4), 142.5)]
    if candidate.exists():
        cases.append(('Repair', native(candidate, 141.2, 146, 8.4), 142.5))
    else:
        p = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Schlachtschiff H.na'
        cases.append(('Schlachtschiff H', native(p, 137.5, 141, 8.4), 138.68))
    width, height = 410, 244
    sheet = Image.new('RGB', (width*3, (height+22)*3), '#19232d')
    d = ImageDraw.Draw(sheet)
    for col,(label, (m,c), z) in enumerate(cases):
        for row, (forward, right) in enumerate((
            ([.83,.38,.41],[0,0,-1]),
            ([.95,.14,-.3],[0,0,-1]),
            ([.00,.996,.08],[0,0,-1]),
        )):
            x, y = col*width, row*(height+22)
            d.text((x+8,y+4), label, fill='#cdd7dc')
            centered_y = 8.98 if label == 'Schlachtschiff H' else 9.04
            q = raster(m,c,np.array([0,centered_y,z]),forward,right,(width,height),115)
            sheet.paste(q,(x,y+22))
    sheet.save(HERE/'bow_comparison.png')
