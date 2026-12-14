from pathlib import Path
import hashlib
import json
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'outputs'/'Los_Angeles_I_V3'
RENDER = HERE/'final_render'
NAME = 'Los_Angeles_I_V3'
SAVE = OUT/(NAME+'.na')
VERIFY = json.loads((HERE/'verification.json').read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


for path in [HERE/'native_audit.json',RENDER/(NAME+'_render.json')]:
    assert json.loads(path.read_text(encoding='utf-8'))['sha256']==VERIFY['sha256']
assert VERIFY['sha256']==digest(SAVE)

picture = Image.new('RGB',(1600,1160),'#172431')
draw = ImageDraw.Draw(picture)
font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',23)
heading = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',34)
draw.text((30,15),'Los Angeles I V3  |  Starboard upper hull',font=heading,fill='#F4F8FF')
draw.text((31,60),'NavalArt world coordinates   ·   Starboard +X   ·   Bow +Z',font=font,fill='#C7D7E8')
for name,label,box in [
    ('right_shoulder','Starboard fairing and inner raised strip',(26,108,1548,590)),
    ('right_bow_cap','Forward termination',(26,744,750,370)),
    ('right_stern_cap','Aft termination',(824,744,750,370)),
]:
    x,y,w,h = box
    view = Image.open(RENDER/(NAME+'_'+name+'.png')).convert('RGB')
    view.thumbnail((w,h),Image.Resampling.LANCZOS)
    picture.paste(view,(x+(w-view.width)//2,y))
    draw.text((x+8,y+h+8),label,font=font,fill='#F4F8FF')
preview = OUT/(NAME+'_Starboard.png')
picture.save(preview)

files = {
    SAVE.name:SAVE,
    preview.name:preview,
    'README.md':HERE/'README.md',
    'checks/verification.json':HERE/'verification.json',
    'checks/native_audit.json':HERE/'native_audit.json',
    'notes/handedness_notes.md':HERE/'handedness_notes.md',
}
for path in sorted(RENDER.iterdir()):
    files['preview/'+path.name] = path
for directory,names in [
    (HERE,('raised_fairing.py','views.json')),
    (HERE.parent/'los_angeles_v2',('build_v2.py','verify_v2.py','build_v2.json')),
    (HERE.parent/'los_angeles_20261128',('build.py','sections.py','study.py','verify.py')),
]:
    for name in names:
        files['work/'+directory.name+'/'+name] = directory/name
base = OUT.parent/'Los_Angeles_I_V2'/'Los_Angeles_I_V2.na'
assert digest(base)==VERIFY['v2_sha256']
files['outputs/Los_Angeles_I_V2/'+base.name] = base
manifest = {name:digest(path) for name,path in files.items()}
bundle = OUT/(NAME+'_Delivery.zip')
with ZipFile(bundle,'w',ZIP_DEFLATED,compresslevel=7) as archive:
    for name,path in files.items():
        archive.write(path,name)
    archive.writestr('SHA256.json',json.dumps(manifest,indent=2))
with ZipFile(bundle) as archive:
    assert archive.testzip() is None
    assert all(hashlib.sha256(archive.read(n)).hexdigest()==v for n,v in manifest.items())
print(bundle, bundle.stat().st_size, digest(bundle))
