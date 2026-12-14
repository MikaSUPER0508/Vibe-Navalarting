from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from core import HERE, REFERENCE
from geometry import geometry
from preview import obj_geometry, view


def combine(groups):
    return tuple(np.concatenate(data) for data in zip(*groups.values()))


def crop(data, low, high):
    tris = data[0]
    use = ((tris.max(1)>=low)&(tris.min(1)<=high)).all(1)
    return [p[use] for p in data]


def panel(sheet, data, labels, views, height):
    font = ImageFont.truetype('arial.ttf',21)
    title = ImageFont.truetype('arial.ttf',29)
    draw = ImageDraw.Draw(sheet)
    width = sheet.width//len(labels)
    for j,label in enumerate(labels):
        draw.text((j*width+24,14),label+'  /  955A',font=title,fill='white')
    for i,(name,camera,bounds) in enumerate(views):
        inputs = data if bounds is None else [crop(d,*bounds) for d in data]
        frame = np.concatenate([d[0].reshape(-1,3) for d in inputs])
        y = 62+i*(height+32)
        for j,d in enumerate(inputs):
            draw.text((j*width+24,y),name,fill=(226,235,245),font=font)
            sheet.paste(view(d,camera,(width,height),frame),(j*width,y+27))


def build(output):
    src = obj_geometry(REFERENCE)
    v1 = combine(geometry(HERE/'Input_955A_V1.na'))
    v2 = combine(geometry(HERE/'955A_V2.na'))
    views = [('STARBOARD',(1,0,0),None),('PORT',(-1,.03,0),None),('OVERHEAD',(0,1,0),None),
             ('BOW QUARTER',(1,.62,.84),None),('STERN QUARTER',(-1,.54,-.92),None)]
    image = Image.new('RGB',(2640,62+len(views)*257),(19,32,43))
    panel(image,[src,v1,v2],['OBJ ×68.81','NAVALART V1','NAVALART V2'],views,225)
    image.save(output/'955A_V2_Comparison.png')
    detail = [
        ('HATCHES AND DECK MARKINGS',(0,1,0),([-7.1,6.8,-15],[7.1,9,17])),
        ('SAIL AND MASTS',(-1,.40,.15),([-2.1,7.5,23.9],[2.1,22,46])),
        ('BOW AND WHITE MARKS',(1,.42,.59),([-7.0,-7.4,62],[7.0,9.3,85.2])),
        ('PUMP-JET MOUTH',(0,.19,-1),([-4.0,-3.42,-85.2],[4.0,4.12,-78.6])),
        ('SIDE FAIRING AND DRAFT MARKS',(1,0,0),([4.3,-6.5,-27],[7.0,8.3,37])),
    ]
    close = Image.new('RGB',(1900,62+len(detail)*352),(19,32,43))
    panel(close,[src,v2],['OBJ ×68.81','NAVALART V2'],detail,320)
    close.save(output/'955A_V2_Details.png')


if __name__=='__main__':
    build(HERE)
