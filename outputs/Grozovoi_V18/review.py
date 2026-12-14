import sys
from pathlib import Path
from PIL import Image, ImageDraw
sys.path.insert(0,'work/grozovoi_v12')
import build_v12 as H
import review_v8 as R
D=Path('OUTPUT/Grozovoi_V18')
D.mkdir(exist_ok=True)
_,t,c=H.B.preview.source_mesh()
views=[
('Bow quarter',[1,.52,.7],[0,3.8,61],[11,4.1],29),
('Foredeck',[.3,1,.5],[0,5.45,61],[6.7,5.8],40),
('Hawse detail',[.48,.24,.88],[1.55,4.42,61.2],[2.1,1.35],112),
('Stern quarter',[.69,.36,-1],[0,1.1,-62],[7.7,4.3],36),
('Stern underside',[.55,-.42,-1],[0,-.25,-63],[6.7,3.6],41),
('Stern pipe',[.12,.0,-1],[0,1.77,-65.7],[1.85,1.2],135),
('Screen base',[1,.32,.21],[6.3,4.4,19.8],[6.5,2.5],43)]
def preview(path,scenes,vs=views):
    tiles=[]
    for label,eye,center,span,px in vs:
        cams=R.view(eye,center,span)
        rr=[R.raster(scene,cams,px)[0] for _,scene in scenes]
        w,h=rr[0].size
        tile=Image.new('RGB',(w*len(rr)+5*(len(rr)-1),h+24),(22,29,39))
        dr=ImageDraw.Draw(tile)
        for j,((name,_),im) in enumerate(zip(scenes,rr)):
            x=j*(w+5);tile.paste(im,(x,24));dr.text((x+6,5),label+'  /  '+name,fill='white')
        tiles.append(tile)
    canvas=Image.new('RGB',(max(v.width for v in tiles),sum(v.height+4 for v in tiles)),(22,29,39))
    y=0
    for tile in tiles:canvas.paste(tile,((canvas.width-tile.width)//2,y));y+=tile.height+4
    canvas.save(path)
if __name__=='__main__':
    output=D/'Grozovoi_V18.na'
    compare_views=[
        ('Starboard hawse and flare',[.75,.13,.55],[1.66,4.39,61.2],[3.35,1.9],82),
        ('Port hawse and flare',[-.75,.13,.55],[-1.66,4.39,61.2],[3.35,1.9],82),
        ('Foredeck and sheer',[.27,1.,.47],[0,5.35,61.0],[6.8,6.0],39),
        *views[3:],
    ]
    preview(D/'Grozovoi_V18_Comparison.png',
            [('OBJ x15',(t,c)),('V18',R.scene(output))],compare_views)
