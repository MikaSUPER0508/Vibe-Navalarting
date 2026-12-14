from pathlib import Path
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"alaska_v3"))
from survey import geometry, np, Image, ImageDraw, raster
from study import uv_colors

objs,_,t,_=geometry()
obj=objs[2]
colors=uv_colors(obj,"usn_cgn_alaska_tx.jpg")
c=t.mean(1)
chosen=(c[:,1]>9.0)&(c[:,2]>-38)&(c[:,2]<23.)
d=Image.new("RGB",(1320,1080),"#18202b")
y=0
for j,(caption,eye,origin,size,pix) in enumerate([
    ("Source front", [.75,.35,.9],[0,19,14],[26,14],21),
    ("Source aft", [.8,.46,-1],[0,17,-16],[26,15],21),
    ("Source port profile", [-1,0,0],[0,27,-7],[33,25],20),
]):
    im,_=raster(t[chosen],colors[chosen],eye,origin,size,pix)
    d.paste(im,(0,y))
    y+=im.height+3
d.crop((0,0,1320,y)).save(D/"source_detail.png")
