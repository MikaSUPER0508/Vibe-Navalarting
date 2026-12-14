import json

from PIL import Image,ImageDraw,ImageFont
import numpy as np

from study import INPUT,HERE,V4,REF
from build import FINAL
from survey import PROJECT
from validate import load,draw_sections,triangles
from delivery import faces,stock_mesh,raster,card


DEST=PROJECT/'outputs/Schlieffen_V5'
FONT='C:/Windows/Fonts/segoeui.ttf'


def colored(path,use_fittings=True):
    parts,groups,mesh=load(path)
    if use_fittings:
        cache=np.load(PROJECT/'work/petro_v14_full_audit_20261121/local_prefabs.npz')
        for i,m in mesh.items():
            if m is None:
                mesh[i]=stock_mesh(parts[i],cache)
    ids=[i for i in parts if mesh[i] is not None]
    return faces(ids,parts,mesh)


def compare(path,left,right,views):
    page=Image.new('RGB',(1400,1055),'#101a26');draw=ImageDraw.Draw(page)
    head=ImageFont.truetype(FONT,28); label=ImageFont.truetype(FONT,18)
    draw.text((24,13),path.stem.replace('_',' ').upper(),font=head,fill='white')
    draw.text((25,57),'V4 USER SAVE',font=label,fill='#f3a9a1');draw.text((711,57),'V5 REBUILD',font=label,fill='#9fdfd8')
    for j,(name,center,n,h,scale) in enumerate(views):
        y=93+j*312
        for a,content in ((24,left),(711,right)):
            page.paste(raster(*content,np.array(center),n,h,(665,282),scale),(a,y+21))
            draw.text((a,y),name,font=label,fill='white')
    page.save(path)


if __name__=='__main__':
    DEST.mkdir(parents=True,exist_ok=True)
    before=colored(INPUT); after=colored(FINAL)
    compare(DEST/'Bow_V4_V5.png',before,after,[
            ('BOW RUN / STEEP STEM',[0,0,132],[1.,.16,.38],[0,0,1],13.1),
            ('SUBMERGED STEM',[0,-6.1,132],[1.,-.05,.55],[0,0,1],23.7),
            ('CONTINUOUS DECK RIM',[0,8,130],[0,1,0],[0,0,1],18.7)])
    compare(DEST/'Stern_V4_V5.png',before,after,[
            ('AFTERBODY',[0,2,-132],[1.,.28,-.70],[0,0,1],25),
            ('STERN DECK',[0,6,-133],[0,1,0],[0,0,1],40),
            ('STERN HAWSE / END VIEW',[0,3,-136.70],[0,.18,-1],[1,0,0],83)])
    compare(DEST/'Marked_Strake_V4_V5.png',before,after,[
            ('FORWARD MIDBODY / MARKED STRAKE',[15,-1.8,26],[1.,0,0],[0,0,-1],10.6),
            ('MIDBODY / FAIRING IN PLAN',[0,0,28],[1.,-.50,.24],[0,0,1],12),
            ('BOW HAWSE / PORT SIDE',[0,5.4,133.8],[-1.,.18,.50],[0,0,1],49)])
    deck=raster(*after,np.array([0,6,-135.15]),[0,1,0],[0,0,1],(960,522),138)
    deck.save(DEST/'Stern_Deck_Closeup.png')
    rt,rc=colored(REF,False)
    ref=raster(rt,rc,np.array([0,0,124.5]),[1.,.12,.35],[0,0,1],(1050,495),19)
    ref.save(DEST/'Wuerttemberg_Bow_Reference.png')
