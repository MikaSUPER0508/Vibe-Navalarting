from collections import Counter
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'gw96_hull'))
from orthogonal import F, f32_world, normals, np
from preview import raster
from PIL import Image, ImageDraw, ImageFont


def load(path):
    parts = ET.parse(path).findall('./ship/part')
    vertices = np.array([f32_world(part) for part in parts])
    colors = [part.find('color').get('hex')[:6] for part in parts]
    return parts, vertices, colors


def render(path, out):
    _, v, colors = load(path)
    t = v[:,F].reshape(-1, 3, 3)
    rgb = np.repeat([[int(col[k:k+2], 16) for k in (0, 2, 4)] for col in colors], 12, axis=0)
    overview = [
        ('Side profile', [1,.09,0], [0,2,2], [108,10.5], 7),
        ('Trapezoidal deck', [0,1,0], [0,0,2], [108,13], 7),
    ]
    details = [
        ('Bow chine', [1,.36,.45], [0,2,87], [26,11], 14),
        ('Quarterdeck and stepped platforms', [1,.75,-.50], [0,4,-79], [27.7,11], 14),
    ]
    rows = [[(label,raster(t,rgb,*view)[0])] for label,*view in overview]
    rows.append([(label,raster(t,rgb,*view)[0]) for label,*view in details])
    sheet = Image.new('RGB', (1528, 50+sum(max(im.height for _,im in row)+32 for row in rows)), (24,32,43))
    draw=ImageDraw.Draw(sheet)
    regular=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    title=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',24)
    draw.text((15,11),'GW96 V4  /  1,200 native parts',font=title,fill='#eef2f5')
    y=50
    for row in rows:
        x=8
        for label,im in row:
            draw.text((x+6,y+4),label,font=regular,fill='#d4dce3')
            sheet.paste(im,(x,y+25))
            x+=im.width+8
        y+=max(im.height for _,im in row)+32
    sheet.save(out)


if __name__ == '__main__':
    parts, v, colors = load(D/'input.na')
    print(Counter(colors), v.min((0,1)), v.max((0,1)))
    print('ABCD issues:', [(p.get('instanceId'), c) for p,w,c in zip(parts,v,colors)
                           if w[:4,2].mean()<=w[4:,2].mean() or normals(w[F[:2]]).sum(0)[2]<=0])
    for part,w,c in zip(parts,v,colors):
        if c not in ('0000FF','00FF00','FF0000'):
            continue
        print(part.get('instanceId'), c, 'X', w[:,0].min().round(3),w[:,0].max().round(3),
              'front', w[[0,2],1:].round(4).tolist(), 'back', w[[4,6],1:].round(4).tolist())
    render(D/'input.na', D/'marked.png')
