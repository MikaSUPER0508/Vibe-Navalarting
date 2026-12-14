from build_v30 import D, BASE, MODEL, S, json, native_meshes
import render_v29 as previous
from PIL import Image, ImageDraw, ImageFont

VIEWS = [
    ('Foredeck and stock bollards', [.55,1.,.61], [.0,5.65,56.2], [8.2,4.75], 142),
    ('Port rail and deck fittings', [-.59,.71,.48], [-2.98,5.66,55.1], [6.1,3.45], 155),
    ('Railing ends at the screen', [.91,.42,.35], [1.2,5.48,22.1], [9.8,3.5], 106),
]
PREVIEW = D / 'Grozovoi_V30_Rails_and_Bollards.png'


def render():
    S.STOCK.update(native_meshes())
    scenes = [previous.W.scene(p) for p in (BASE,MODEL)]
    margin,gutter,width,bg = 16,8,780,(23,30,41)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    title = ImageFont.truetype('C:/Windows/Fonts/arial.ttf',26)
    rows = []
    for view in VIEWS:
        imgs = [previous.scene_image(scene,view) for scene in scenes]
        height = round(imgs[0].height*width/imgs[0].width)
        row = Image.new('RGB',(2*width+gutter,height+30),bg)
        pen = ImageDraw.Draw(row)
        for j,(img,tag) in enumerate(zip(imgs,('V29','V30'))):
            x = j*(width+gutter)
            row.paste(img.resize((width,height),Image.Resampling.LANCZOS),(x,30))
            pen.text((x+7,3),f'{tag}  |  {view[0]}',font=font,fill='white')
        rows.append(row)
    sheet = Image.new('RGB',(rows[0].width+2*margin,58+sum(row.height+12 for row in rows)),bg)
    ImageDraw.Draw(sheet).text((margin,14),'Grozovoi  /  Continuous rails and stock bollards',font=title,fill='white')
    y = 58
    for row in rows:
        sheet.paste(row,(margin,y))
        y += row.height+12
    sheet.save(PREVIEW,optimize=True)
    info = {'input_sha256':S.digest(BASE),'model_sha256':S.digest(MODEL),'file':PREVIEW.name,
            'image_sha256':S.digest(PREVIEW),'views':[v[0] for v in VIEWS],
            'mesh_source':'Saved transforms and real game prefab meshes'}
    (D/'Preview.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print(PREVIEW,flush=True)


if __name__=='__main__':
    render()

