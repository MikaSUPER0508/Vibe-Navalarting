from pathlib import Path
import hashlib
import json
import shutil
from zipfile import ZipFile, ZIP_DEFLATED
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_v2 import BASELINE, HERE, OUT, PREVIOUS, digest
from verify_v2 import decode
from build_v2 import F
from sections import section


def cross_section(path, target, count):
    im = Image.new('RGB',(1180,770),'#121A23')
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',30)
    small = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',21)
    draw.text((55,30),'Los Angeles I V2  |  Solid midship section',fill='#F6F8FB',font=font)
    draw.text((55,75),'Z = 0.00 m   ·   Actual geometry read from the NavalArt save',fill='#BBC8D5',font=small)
    ox,oy,scale = 590,438,54
    for x in range(-8,9):
        xx = ox+x*scale
        draw.line((xx,140,xx,715),fill='#253241',width=1)
    for y in range(-5,6):
        yy = oy-y*scale
        draw.line((150,yy,1030,yy),fill='#253241',width=1)
        draw.text((110,yy-13),str(y),fill='#A7B7C9',font=small)
    ship = ET.parse(path).getroot().find('ship')
    for p in ship.findall('part')[:count]:
        v = decode(p)
        if v[:,2].min()<0<v[:,2].max():
            points = section(v[F],2,0,(0,1)).reshape(-1,2)
            d = points-points.mean(0)
            coords = points[np.argsort(np.arctan2(d[:,1],d[:,0]))]
            draw.polygon([(ox+x*scale,oy-y*scale) for x,y in coords],
                         fill='#'+p.find('color').get('hex'),outline='#52667A')
    draw.line((150,oy,275,oy),fill='#BCC8D4',width=2)
    draw.line((905,oy,1030,oy),fill='#BCC8D4',width=2)
    draw.text((55,723),'Y in meters',fill='#BBC8D5',font=small)
    im.save(target)


save = OUT/'Los_Angeles_I_V2.na'
render = HERE/'final_render'
ver = json.loads((HERE/'verification_v2.json').read_text(encoding='utf-8'))
assert ver['sha256']==digest(save)
assert not ver['nonpositive_sampled_jacobians'] and not ver['joins']['unequal_diagonal_faces']
assert json.loads((HERE/'native_audit.json').read_text(encoding='utf-8'))['sha256']==digest(save)
assert json.loads((render/'Los_Angeles_I_V2_render.json').read_text(encoding='utf-8'))['sha256']==digest(save)
cross_section(save,render/'Los_Angeles_I_V2_solid_section.png',ver['solid_hull']['parts'])
entries = {save.name:save,'README.md':HERE/'README.md',
           'outputs/Los_Angeles_I/Los_Angeles_I.na':BASELINE}
for name in ('build_v2.json','verification_v2.json','native_audit.json'):
    entries['checks/'+name]=HERE/name
for name in ('build_v2.py','verify_v2.py','views.json'):
    entries['work/los_angeles_v2/'+name]=HERE/name
for name in ('build.py','study.py','sections.py','verify.py'):
    entries['work/los_angeles_20261128/'+name]=PREVIOUS/name
for p in sorted(render.iterdir()):
    entries['preview/'+p.name]=p
checks = {name:digest(p) for name,p in entries.items()}
target = OUT/'Los_Angeles_I_V2_Delivery.zip'
with ZipFile(target,'w',ZIP_DEFLATED,compresslevel=7) as archive:
    for name,p in entries.items():
        archive.write(p,name)
    archive.writestr('SHA256.json',json.dumps(checks,indent=2))
with ZipFile(target) as archive:
    assert archive.testzip() is None
    assert all(hashlib.sha256(archive.read(k)).hexdigest()==v for k,v in checks.items())
shutil.copyfile(render/'Los_Angeles_I_V2_overview.png',OUT/'Los_Angeles_I_V2_Preview.png')
print(target, target.stat().st_size, digest(target))
