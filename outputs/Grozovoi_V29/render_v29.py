from build_v29 import D, BASE, MODEL, S, json, np, read_prefabs
import review_v8 as W
from PIL import Image, ImageDraw, ImageFont

VIEWS = [
    ('Main deck and platform break', [1,.38,.22], [0,5.,17.], [17.4,4.6], 44),
    ('Foredeck and mooring openings', [.47,1.,.65], [.3,5.75,59.7], [8.5,5.3], 74),
    ('Aft platform and short rails', [.80,.65,-.55], [.1,6.1,-33.5], [7.0,3.25], 92),
    ('Transom turn', [.7,.65,-1.], [2.4,3.6,-65.65], [5.7,2.6], 110),
]
PREVIEW = D / 'Grozovoi_V29_Native_Rails.png'


def scene_image(scene, view):
    _, eye, center, span, density = view
    img, depth = W.raster(scene, W.view(eye, center, span), density)
    rgb = np.asarray(img).copy()
    rgb[~np.isfinite(depth)] = [195,207,215]
    return Image.fromarray(rgb)


def render():
    S.STOCK.update(read_prefabs())
    old_scene, new_scene = W.scene(BASE), W.scene(MODEL)
    font_name = 'C:/Windows/Fonts/arial.ttf'
    font = ImageFont.truetype(font_name, 21)
    title_font = ImageFont.truetype(font_name, 28)
    margin, gutter, bg = 18, 8, (23,30,41)
    rows = []
    for view in VIEWS:
        images = [scene_image(scene,view) for scene in (old_scene,new_scene)]
        imgs = [im.resize((750,round(im.height*750/im.width)),Image.Resampling.LANCZOS) for im in images]
        width, height = imgs[0].size
        row = Image.new('RGB',(2*width+gutter,height+30),bg)
        pen = ImageDraw.Draw(row)
        for index, (im, version) in enumerate(zip(imgs, ('V28', 'V29'))):
            x = index*(width+gutter)
            pen.text((x+6,0), f'{version}  |  {view[0]}',font=font,fill='white')
            row.paste(im,(x,30))
        rows.append(row)
    sheet = Image.new('RGB',(rows[0].width+2*margin,68+sum(r.height+14 for r in rows)),bg)
    ImageDraw.Draw(sheet).text((margin,16),'Grozovoi  /  NavalArt stock railings',font=title_font,fill='white')
    y = 60
    for row in rows:
        sheet.paste(row,(margin,y))
        y += row.height+14
    sheet.save(PREVIEW, optimize=True)
    (D / 'Preview.json').write_text(json.dumps({'input_sha256': S.digest(BASE),
             'model_sha256': S.digest(MODEL), 'file': PREVIEW.name,
             'image_sha256': S.digest(PREVIEW), 'views': [v[0] for v in VIEWS],
             'mesh_source': 'Saved transforms and real game prefab meshes'},indent=2),encoding='utf-8')
    print(PREVIEW, flush=True)


if __name__ == '__main__':
    render()

