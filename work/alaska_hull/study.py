from io import BytesIO
import sys
import zipfile
from source import D, ARCHIVE, np, read_source
from PIL import Image, ImageDraw

sys.path.append(str(D.parent / "gw96_hull"))
from preview import raster


def texture(name):
    with zipfile.ZipFile(ARCHIVE, metadata_encoding="gbk") as z:
        return np.asarray(Image.open(BytesIO(z.read("textures/" + name))).convert("RGB"))


def uv_colors(obj, name):
    tex = texture(name)
    h, w = tex.shape[:2]
    u, v = obj.uv.mean(axis=1).T
    return tex[(np.mod(1 - v, 1) * h).astype(int), (np.mod(u, 1) * w).astype(int)]


def analyze():
    objs, _ = read_source()
    o = objs[2]
    idx = np.sort(o.components()[0])
    t = o.vertices[o.faces]
    color = uv_colors(o, "usn_cgn_alaska_tx.jpg")
    print("component 0 face index ranges, with bounds of each run or block")
    for run in np.split(idx, np.where(np.diff(idx) > 1)[0] + 1):
        if len(run) < 5:
            continue
        for a in range(0,len(run),125):
            r = run[a:a+125]
            q=t[r].reshape(-1,3)
            print(r[0],r[-1],len(r),q.min(0).round(2),q.max(0).round(2), np.median(color[r],axis=0).astype(int))
    o5 = objs[5]
    tc = o5.vertices[o5.faces]
    color5 = uv_colors(o5, "usn_cgn_alaska_deck_tx.jpg")
    inds = np.concatenate([o5.components()[i] for i in (0,3,5,7,23,24)])
    views = [
        ('OBJ 2: largest component and main decks', [1,0,0], [0,17,0], [112,29], 5),
        ('OBJ 2: largest component and main decks', [0,1,0], [0,0,0], [112,17], 5),
        ('OBJ 2: largest component and main decks', [1,.43,.41], [0,12,0], [109,35], 5),
        ('Longitudinal regions of OBJ face order', [1,0,0], [0,17,0], [112,29], 5),
    ]
    out = Image.new('RGB',(1120,1160), '#18202b')
    draw = ImageDraw.Draw(out)
    y = 0
    for j, (title, eye, center, half, px) in enumerate(views):
        if j==3:
            colors = np.random.default_rng(10).integers(70,245,size=(70,3))[(idx//125).astype(int)]
        else:
            colors = color[idx]
        im,_ = raster(np.concatenate([t[idx],tc[inds]]),np.concatenate([colors,color5[inds]]),eye,center,half,px)
        draw.text((8,y+6),title,fill='white')
        out.paste(im,(0,y+24))
        y += im.height+24
    out.crop((0,0,1120,y)).save(D / 'source_study.png')


if __name__ == '__main__':
    analyze()
