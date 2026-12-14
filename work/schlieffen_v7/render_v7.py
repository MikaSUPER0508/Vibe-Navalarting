import json

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from survey_v7 import HERE, INPUT, source
from survey import PROJECT
from check_v6 import resolved
from delivery import faces, raster


OUTPUT = PROJECT/'outputs/Schlieffen_V7'
FONT = 'C:/Windows/Fonts/segoeui.ttf'


def compare(path,title,columns,views):
    canvas=Image.new('RGB',(1800,96+268*len(views)),'#14212c')
    d=ImageDraw.Draw(canvas); heading=ImageFont.truetype(FONT,27); label=ImageFont.truetype(FONT,17)
    d.text((23,13),title,fill='white',font=heading)
    for i,(name,tri,color) in enumerate(columns):
        x=22+i*594;d.text((x,62),name,fill='#b6d4d4',font=label)
        for j,(region,center,n,h,scale) in enumerate(views):
            y=91+j*268
            d.text((x,y),region,fill='white',font=label)
            image=raster(tri,color,np.asarray(center),n,h,(570,234),scale)
            canvas.paste(image,(x,y+25))
    canvas.save(path)


def main():
    OUTPUT.mkdir(parents=True,exist_ok=True)
    plan=json.loads((HERE/'Build.json').read_text(encoding='utf8'));candidate=HERE/plan['filename']
    old,_,om=resolved(INPUT,True);new,_,nm=resolved(candidate,True)
    h,d,s,ad,l=source();all_tri=np.concatenate([h,d,s,ad,l]);colors=np.concatenate([
        np.repeat([c],len(t),axis=0) for t,c in zip((h,d,s,ad,l),[(113,118,121),(105,114,118),
                 (113,118,121),(170,149,115),(86,93,96)])])
    cols=[('SOURCE OBJ ×15',all_tri,colors),('V6 SAVE',*faces(old,old,om)),('V7 CANDIDATE',*faces(new,new,nm))]
    compare(OUTPUT/'Bow_3Way.png','SCHLIEFFEN V7 / BOW HAWSES',cols,[
        ('STARBOARD',[3,5.82,133.87],[1,.1,.08],[0,0,-1],59),
        ('PORT',[-3,5.82,133.87],[-1,.12,.08],[0,0,1],59),
        ('FOREDECK',[0,8.7,132.7],[0,1,.035],[0,0,1],35)])
    compare(OUTPUT/'Stern_3Way.png','SCHLIEFFEN V7 / STERN HAWSE',cols,[
        ('HAWSE',[0,3,-136.73],[0,.19,-1],[1,0,0],78),
        ('STERN CURVE',[0,2.5,-132.4],[1,.3,-.65],[0,0,1],33),
        ('AFTERDECK',[0,5.6,-135.5],[0,1,0],[0,0,1],93)])
    from sections import source_arrays
    v,objs,pr=source_arrays()
    aux=np.concatenate([v[f] for (name,mat),f in objs.items() if name.startswith('gsb038')]);auxc=np.repeat([[113,118,121]],len(aux),axis=0)
    cols[0]=('SOURCE OBJ ×15',aux,auxc)
    compare(OUTPUT/'Upper_and_Belt.png','SCHLIEFFEN V7 / DECK AND ARMOR BELT',cols,[
      ('UPPER DECKHOUSES',[0,11.6,1.0],[.92,.48,.02],[0,0,1],4.65),
      ('SLOPED BELT / STARBOARD',[12.9,3.05,64.62],[1,.07,.04],[0,0,1],10.5)])


if __name__=='__main__':
    main()
