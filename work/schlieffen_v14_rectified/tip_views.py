import numpy as np
from stage import HERE, V13
from inspect_inputs import source
from delivery import raster
from PIL import Image

def preview():
    data=source()
    sets=[(k,t) for k,t in data.items() if k.startswith("bow_1") and t[:,:,2].max()>141.1 and t[:,:,1].max()>9.1]
    t=np.concatenate([a for k,a in sets])
    rgb=np.concatenate([np.tile([138,143,146] if k in ("bow_1_0.0","bow_1_1.0") else [157,159,158],(len(a),1)) for k,a in sets])
    out=Image.new("RGB",(1320,840))
    for j,v in enumerate(([-1.,.38,.10],[-.92,.50,-.4],[0.,.98,.22],[.92,.55,.42])):
        p=raster(t,rgb,np.array([0.,9.37,142.0]),v,[0.,0.,1.],(660,420),140.)
        out.paste(p,((j%2)*660,(j//2)*420))
    out.save(HERE/"OBJ_艏尖导缆.png")

if __name__=="__main__":
    preview()

