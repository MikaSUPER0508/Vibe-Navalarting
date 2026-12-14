import json
import numpy as np
from PIL import ImageDraw,ImageFont

from base import CANDIDATE, HERE, PROJECT, read_full
from delivery import faces
import see


def main():
    see.HERE=HERE
    _,p,g,m=read_full(CANDIDATE)
    native=faces(list(p),p,m)
    f=np.load(PROJECT/"work/schlieffen_v10_fair_hull/source_hull.npz")
    reference=np.concatenate([f["bow_1_0.0"],f["bow_1_1.0"]])
    stock=np.load(HERE/"source_guides.npz")
    reference=np.concatenate([reference,stock["gm065_firelead__gm065_13"]])
    ref=(reference,np.tile([120,131,135],(len(reference),1)))
    q=json.loads((HERE/"verification.json").read_bytes())["anchor_recesses"][1]
    coord=np.asarray(q["source_center_m"])
    view=np.array([-1.,0.,0.])
    see.compare("V13_锚洞位置对照.png",[("施里芬原 OBJ",*ref),("NavalArt V13 回读",*native)],[
        ("同向舷侧视图",coord+[0.,.42,2.80],view,[0.,0.,1.],52.),
        ("顺斜管轴线看外端",coord,q["normal"],[1.,0.,0.],105.)
    ], (545,306))
    from PIL import Image
    file=HERE/"V13_锚洞位置对照.png"
    im=Image.open(file)
    draw=ImageDraw.Draw(im)
    font=ImageFont.truetype(see.FONT,13)
    for col in range(2):
        x=12+col*(545+12)+545*.5-2.8*52
        y=70+306*.5+.42*52
        r=34
        draw.ellipse((x-r,y-r,x+r,y+r),outline="#e85a51",width=2)
    im.save(file)

if __name__=="__main__":
    main()

