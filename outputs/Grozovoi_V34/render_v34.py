
from build_v34 import *
from render_v33 import scene, W, Image, ImageDraw, ImageFont, BG

PREVIEW = D / "Grozovoi_V34_Bridge_Column.png"


def render():
    scenes = [scene(R.read(path)[1]) for path in (BASE, OUT)]
    views = [("Starboard bridge", [.90,.43,.29], [0,13.15,16.48], [3.95,3.45]),
             ("Port bridge", [-.90,.29,.41], [0,13.13,16.48], [3.95,3.45])]
    rows = []
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 21)
    width = 530
    for label, eye, center, span in views:
        imgs = []
        for s in scenes:
            im,depth = W.raster(s,W.view(eye,center,span),120)
            pixels = np.array(im)
            pixels[~np.isfinite(depth)] = [182,197,208]
            im = Image.fromarray(pixels)
            imgs.append(im.resize((width,round(width*im.height/im.width)),Image.Resampling.LANCZOS))
        row = Image.new("RGB", (width*2+10,imgs[0].height+32), BG)
        pen = ImageDraw.Draw(row)
        for j, view in enumerate(imgs):
            x=j*(width+10)
            pen.text((x+8,4),f"V{33+j}  /  {label}",fill="white",font=font)
            row.paste(view,(x,30))
        rows.append(row)
    result = Image.new("RGB",(width*2+30,sum(p.height+8 for p in rows)+12),BG)
    y=8
    for row in rows:
        result.paste(row,(10,y))
        y+=row.height+8
    result.save(PREVIEW,optimize=True)
    data={"model_sha256":S.digest(OUT),"input_sha256":S.digest(BASE),"preview":PREVIEW.name,
          "image_sha256":S.digest(PREVIEW),"views_closed":[v[0] for v in views],
          "render_types":["0","701"]}
    (D/"Preview.json").write_text(json.dumps(data,indent=2),encoding="utf-8")


if __name__ == "__main__":
    render()

