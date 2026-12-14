from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
V3 = D.parent / 'alaska_v3'
sys.path.insert(0, str(V3))
from survey import geometry, load, native, np, raster, Image, ImageDraw
from sculpt import groups, ids, xml_xyz, UPPER
from study import uv_colors
from layout import unit

INPUT = D / 'input.na'
PREVIOUS = ROOT / 'OUTPUT/Alaska_Hull_V3.3.na'


def meshes(parts, stock):
    result = {}
    for i, part in parts.items():
        key = part.get('id')
        if key in ('0', '701'):
            v, f = native.mesh(part)
            result[i] = v[f]
        elif key in stock:
            v = stock[key] * xml_xyz(part.find('scale'))
            result[i] = v @ native.rotation(part.find('rotation')).T + xml_xyz(part.find('position'))
    return result


def render_view(triangles, colors, eye, center, half, px):
    points = triangles - center
    view = unit(np.array(eye))
    right = unit(np.cross([0,1,0],view)) if abs(view[1]) < .999 else np.array([0,0,-1.])
    up = np.cross(view,right)
    a,b = points@right,points@up
    ok = (a.min(1)<half[0])&(a.max(1)>-half[0])&(b.min(1)<half[1])&(b.max(1)>-half[1])
    image,_ = raster(triangles[ok],colors[ok],eye,center,half,px)
    return image


VIEWS = [
    ('Hangar aft', [.50,.23,-1], [0,12.1,-33], [14,8], 24),
    ('Upper mast', [.76,.14,.75], [0,40.4,1], [10,14], 21),
    ('Main mast base', [.83,.32,-.62], [0,25.1,0], [14.5,9.5], 22),
    ('Starboard upper works', [1,.12,.10], [0,18,-9], [32,10], 20),
]


def survey():
    obj, _, t, _ = geometry()
    c = obj[2].components()
    src_hex = uv_colors(obj[2], 'usn_cgn_alaska_tx.jpg')
    source = D / 'Source_components.txt'
    with source.open('w', encoding='utf-8') as out:
        for i,s in enumerate(c):
            v = np.unique(t[s].reshape(-1,3), axis=0)
            lo,hi = v.min(0),v.max(0)
            if hi[1]<7 or lo[2]>35 or hi[2]<-65:
                continue
            box = [*lo,*hi]
            print(f'{i:3} {len(s):4}  '+ ' '.join(f'{x:8.3f}' for x in box), file=out)
    tree, p = load(INPUT)
    _, prev = load(PREVIOUS)
    change = [i for i in prev.keys() & p.keys() if ET.tostring(p[i]) != ET.tostring(prev[i])]
    print('Input',sha256(INPUT.read_bytes()).hexdigest(),len(p),Counter(q.get('id') for q in p.values()))
    print('Live difference',len(change),'changed',sorted(p.keys()-prev.keys()),'added',sorted(prev.keys()-p.keys()),'removed')
    stock = np.load(D.parent/'alaska_faces/stock.npz')
    ms = meshes(p,stock)
    refs = {}
    for folder in (V3,D.parent/'alaska_faces'):
        doc = json.loads((folder/'Build.json').read_text('utf-8'))
        refs.update(doc.get('construction',{}))
    with (D/'Input_regions.txt').open('w',encoding='utf-8') as out:
        for k, gp in groups(tree.find('ship')).items():
            print(k,len(ids(gp)),file=out)
        for i,t1 in ms.items():
            v = t1.reshape(-1,3)
            lo, hi = v.min(0),v.max(0)
            if hi[1]<9 or lo[2]>27 or hi[2]<-53:
                continue
            if p[i].get('id') == '701' and hi[1]<10 and np.ptp(v[:,0])>10:
                continue
            print(f'{i:5} {p[i].get("id"):>4} '+ ' '.join(f'{x:8.3f}' for x in [*lo,*hi]),
                  refs.get(str(i),{}).get('label',''),file=out)

    live_tri = np.concatenate(list(ms.values()))
    live_colors = np.concatenate([np.tile(bytes_color(p[i]),(len(m),1)) for i,m in ms.items()])
    for i,(label,eye,center,half,px) in enumerate(VIEWS):
        a = render_view(t,src_hex,eye,center,half,px)
        b = render_view(live_tri,live_colors,eye,center,half,px)
        canvas = Image.new('RGB',(a.width+b.width,a.height+23),'#18202B')
        canvas.paste(a,(0,23))
        canvas.paste(b,(a.width,23))
        d = ImageDraw.Draw(canvas)
        d.text((9,5),f'{label} / OBJ',fill='white')
        d.text((a.width+9,5),f'{label} / live V3.3',fill='white')
        canvas.save(D/f'Compare_{i}.png')


def bytes_color(part):
    color = part.find('color').get('hex')
    return [int(color[i:i+2],16) for i in (0,2,4)]


if __name__ == '__main__':
    survey()
