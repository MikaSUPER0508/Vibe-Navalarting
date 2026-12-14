from build_v9 import *
import review_v8 as V
from PIL import Image, ImageDraw,ImageFont

def generate():
    _,q,c=B.preview.source_mesh()
    rows=[('Stern transom',[1,-.41,-.94],[0,1,-62.1],[8.4,3.5],54),
          ('Aft run',[1,-.39,-.63],[0,-.3,-56.4],[13.1,3.6],36),
          ('Bow sheer',[1,.38,.60],[0,2.2,60],[10.9,5.3],35),
          ('Anchor pocket',[1,.28,.34],[1.65,4.22,61.4],[2.85,1.72],102),
          ('Port screen',[-1,.19,.13],[-6.3,4.35,20],[6.5,2.25],55)]
    sc=[(q,c),V.scene(INPUT),V.scene(MODEL)]
    a=[]
    f=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    for title,eye,center,span,res in rows:
        cam=V.view(eye,center,span)
        scenes=[V.raster(scene,cam,res) for scene in sc]
        w,h=scenes[0][0].size
        row=Image.new('RGB',(w*3+12,h+25),(23,30,41)); dr=ImageDraw.Draw(row)
        for i,((im,_),label) in enumerate(zip(scenes,['OBJ','V8 marked','V9'])):
            x=i*(w+6)
            dr.text((x+7,3),title+' / '+label,font=f,fill='white')
            row.paste(im,(x,24))
        a.append(row)
        s0,s1,s2=[t[1] for t in scenes]
        print(title,'V8',B.preview.stats(s0,s1),'V9',B.preview.stats(s0,s2),flush=True)
    out=Image.new('RGB',(max(i.width for i in a)+8,sum(i.height+6 for i in a)+4),(23,30,41))
    y=4
    for row in a:
        out.paste(row,((out.width-row.width)//2,y)); y+=row.height+6
    out.save(OUT/'Grozovoi_V9_Comparison.png')

if __name__=='__main__':
    generate()

