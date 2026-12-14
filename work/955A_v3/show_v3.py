import json
from itertools import product
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v3 import HERE
from geometry import geometry
from preview import obj_geometry, view
from show_v2 import combine, panel


def render(source):
    data = [obj_geometry(source),combine(geometry(HERE/'955A_V3.na'))]
    views = [
        ('STARBOARD',(1,0,0),None),
        ('PORT',(-1,0,0),None),
        ('OVERHEAD',(0,1,0),None),
        ('BOW QUARTER',(1,.54,.85),None),
        ('STERN QUARTER',(-1,.44,-.92),None),
    ]
    labels = ['SUBMERGED OBJ ×68.81','NAVALART V3']
    sheet = Image.new('RGB',(1960,62+len(views)*257),(19,32,43))
    panel(sheet,data,labels,views,225)
    sheet.save(HERE/'955A_V3_Comparison.png')

    details = [
        ('SAIL CONTOUR',(1,.35,.24),([-2.2,8.05,24],[2.2,12,46])),
        ('DEPLOYED FORWARD PLANES',(1,.42,.62),([-12.4,-.2,67.6],[12.4,1.2,72.0])),
        ('FORWARD PLANE POCKET',(1,0,.04),([6.0,-.18,67.5],[12.3,1.1,72])),
        ('PUMP-JET OPENING',(0,.19,-1),([-4.0,-3.42,-85.2],[4.0,4.12,-78.6])),
    ]
    width,height = 980,280
    sheet = Image.new('RGB',(width*2,62+len(details)*312),(19,32,43))
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype('arial.ttf',29)
    small = ImageFont.truetype('arial.ttf',21)
    for j,label in enumerate(labels):
        draw.text((j*width+24,14),label+'  /  955A',font=title,fill='white')
    for i,(title,direction,(lo,hi)) in enumerate(details):
        y = 62+i*312
        frame = np.array(list(product(*zip(lo,hi))))
        for j,model in enumerate(data):
            draw.text((j*width+24,y),title,font=small,fill='white')
            sheet.paste(view(model,direction,(width,height),frame),(j*width,y+27))
    sheet.save(HERE/'955A_V3_Details.png')


if __name__=='__main__':
    b = json.loads((HERE/'Build.json').read_text('utf-8'))
    render(Path(b['reference']))
