from build_v12 import *
import review_v8 as RV
from PIL import Image,ImageDraw,ImageFont
def view12():
    _,_,groups=read(INPUT)
    scenes=[RV.scene(src) for src in [INPUT,MODEL]]
    views=[('Foredeck inlets',[.57,1.,.20],[1.9,5.48,59.5],[2.0,1.8],142),
           ('Bow hawse',[1,.14,.22],[1.49,4.21,61.39],[1.85,1.40],160),
           ('Counter stern opening',[.20,.09,-1],[0,1.82,-65.72],[1.69,1.36],160),
           ('Bow sheer',[1,.38,.60],[0,3.45,60.8],[10.9,4.3],45),
           ('Aft deck edge',[1,.43,-.87],[.45,2.82,-64.8],[8.,3.4],53)]
    views.insert(2,('Hawse closeup (anchors hidden)',[.44,.10,.9],[1.49,4.21,61.39],[1.85,1.40],160))
    bare=[RV.scene(src,set(groups)-{'Bow Anchors'}) for src in (INPUT,MODEL)]
    imgs=[]
    for title,eye,center,span,px in views:
        cam=RV.view(eye,center,span)
        im=[RV.raster(sc,cam,px)[0] for sc in (bare if 'hidden' in title else scenes)]
        w,h=im[0].size
        row=Image.new('RGB',(w*2+8,h+27),(23,30,41))
        dr=ImageDraw.Draw(row)
        f=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',17)
        for j,a in enumerate(im):
            x=j*(w+8);row.paste(a,(x,25));dr.text((x+6,4),title+'  /  '+('V11' if j==0 else 'V12'),font=f,fill='white')
        imgs.append(row)
    out=Image.new('RGB',(max(a.width for a in imgs),sum(a.height+6 for a in imgs)),(23,30,41));y=0
    for a in imgs:out.paste(a,((out.width-a.width)//2,y));y+=a.height+6
    out.save(OUT/'Grozovoi_V12_Comparison.png')
    out.thumbnail((1770,1790));out.save(D/'preview.png')
if __name__=='__main__':view12()


