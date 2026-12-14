from PIL import Image,ImageDraw,ImageFont
import numpy as np

from study_v6 import INPUT
from build_v6 import FINAL
from check_v6 import resolved
from survey import PROJECT
from delivery import faces,raster
from mesh_patch import source


DEST=PROJECT/'outputs/Schlieffen_V6'
FONT='C:/Windows/Fonts/segoeui.ttf'


def compare(reference,baseline,candidate,title,views,file):
    out=Image.new('RGB',(2080,1030),'#101a26');d=ImageDraw.Draw(out)
    font=ImageFont.truetype(FONT,28); label=ImageFont.truetype(FONT,18)
    d.text((24,14),title,fill='white',font=font)
    columns=[(22,reference,'SOURCE OBJ ×15','#dddcd1'),(710,baseline,'V5 USER SAVE','#f1aaa4'),
             (1398,candidate,'V6  /  ROUND HAWSE PIPES','#b2d7d6')]
    for x,_,heading,color in columns:
        d.text((x,61),heading,fill=color,font=label)
    for i,(name,center,n,h,scale) in enumerate(views):
        pos=100+i*311
        for x,(t,c),_,_ in columns:
            out.paste(raster(t,c,np.asarray(center),n,h,(652,277),scale),(x,pos+24))
            d.text((x,pos),name,fill='white',font=label)
    out.save(file)


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    p,g,m=resolved(INPUT,True);a,b=faces(p,p,m)
    p,g,m=resolved(FINAL,True);q,r=faces(p,p,m)
    shell,foredeck,stern,afterdeck,liner=source()
    swatches=[(rgb,len(t)) for rgb,t in [((106,110,114),shell),((108,115,116),foredeck),
               ((106,110,114),stern),((170,149,117),afterdeck),((86,92,94),liner)]]
    rt=np.concatenate([shell,foredeck,stern,afterdeck,liner])
    rc=np.concatenate([np.repeat([rgb],n,axis=0) for rgb,n in swatches])
    compare((rt,rc),(a,b),(q,r),'SCHLIEFFEN   /   PORT AND STARBOARD',[
      ('STARBOARD HAWSE',[3,5.65,133.9],[1,.1,.08],[0,0,-1],68),
      ('PORT HAWSE',[-3,5.65,133.9],[-1,.12,.08],[0,0,1],68),
      ('FOREDECK COAMINGS',[0,8.7,131.3],[0,1,0],[0,0,1],36)],DEST/'Bow_Hawse_V5_V6.png')
    compare((rt,rc),(a,b),(q,r),'SCHLIEFFEN   /   STERN HAWSE',[
      ('STERN OPENING',[0,3,-136.73],[0,.19,-1],[1,0,0],92),
      ('SHARED STERN CURVE',[0,2.5,-133.4],[1,.3,-.65],[0,0,1],44),
      ('AFTERDECK COAMING',[0,5.6,-135.5],[0,1,0],[0,0,1],115)],DEST/'Stern_Hawse_V5_V6.png')


if __name__=='__main__':
    main()
