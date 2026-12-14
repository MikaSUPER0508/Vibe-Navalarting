from build_v10 import *
import review_v8 as RV
from PIL import Image,ImageDraw,ImageFont

REGIONS=[
    ('Entire hull', [1,.14,.04],[0,0,0],[70,8.3],12),
    ('Bow profile and sheer',[1,.39,.60],[0,1.75,60.8],[11.6,5.8],42),
    ('Anchor pocket and chain opening',[1,.31,.34],[1.50,4.21,61.0],[2.78,1.82],103),
    ('Bottom of stern and shaft support',[1,-.42,-.59],[0,-.24,-58.4],[10.8,4.25],44),
    ('Stern closure',[1,-.38,-.98],[0,1.40,-63.4],[8.2,3.90],54),
    ('Bow interface seen forward',[1,.12,.12],[2.22,1.02,54.4],[4.6,5.3],54),
]

def draw():
    _,q,c=B.preview.source_mesh()
    src=(q,c)
    a=RV.scene(P/'outputs'/'Grozovoi_V9'/'Grozovoi_V9.na')
    b=RV.scene(MODEL)
    measured={}
    comparisons=[]
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',16)
    for n,(label,eye,ctr,lims,px) in enumerate(REGIONS):
        cam=RV.view(eye,ctr,lims)
        views=[RV.raster(k,cam,px) for k in (src,a,b)]
        sam=[z[1] for z in views]
        measured[label]={'V9':B.preview.stats(sam[0],sam[1]),'V10':B.preview.stats(sam[0],sam[2])}
        print(label,measured[label],flush=True)
        w,h=views[0][0].size
        img=Image.new('RGB',(w*3+12,h+27) if n else (w,3*(h+27)),(23,30,41))
        draw=ImageDraw.Draw(img)
        for j,((im,_),ver) in enumerate(zip(views,['OBJ ×15','V9 before deletion','V10'])):
            x,y=(j*(w+6),0) if n else (0,j*(h+27))
            draw.text((x+7,y+4),label+' / '+ver,font=font,fill='white')
            img.paste(im,(x,y+25))
        comparisons.append(img)
    canvas=Image.new('RGB',(max(q.width for q in comparisons)+12,sum(q.height+7 for q in comparisons)+6),(23,30,41))
    y=5
    for q in comparisons:
        canvas.paste(q,((canvas.width-q.width)//2,y)); y+=q.height+7
    canvas.save(OUT/'Grozovoi_V10_Comparison.png')
    canvas.thumbnail((2100,2000))
    canvas.save(D/'Comparison_small.png')
    (D/'Render_metrics.json').write_text(json.dumps(measured,indent=2),encoding='utf8')

if __name__=='__main__':draw()

