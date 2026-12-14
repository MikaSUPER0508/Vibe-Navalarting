
from build_v12 import *
import review_v8 as RV
from PIL import Image
_,_,g=read(MODEL)
scenes=[RV.scene(src,set(g)-{'Bow Anchors'}) for src in [INPUT,MODEL]]
for j,df in enumerate([([1,.14,.22],[1.49,4.21,61.39],[1.85,1.40]),([.44,.10,.9],[1.49,4.21,61.39],[1.85,1.40])]):
    images=[RV.raster(sc,RV.view(*df),190)[0] for sc in scenes]
    w,h=images[0].size
    c=Image.new('RGB',(w*2+8,h))
    for k,x in enumerate(images):c.paste(x,((w+8)*k,0))
    c.save(D/f'qa_anchor_{j}.png')

