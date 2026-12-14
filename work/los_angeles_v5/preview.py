from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from build_v5 import D, OUT, MODEL, BASE, digest


def main():
    folder=D/'render'
    for label,src in [('Before',BASE),('After',MODEL)]:
        report=json.loads((folder/f'{label}_render.json').read_text(encoding='utf-8'))
        assert report['sha256']==digest(src)
    w,h=1600,775
    panel=Image.new('RGB',(w,h),'#172430');d=ImageDraw.Draw(panel)
    font='C:/Windows/Fonts/segoeui.ttf'
    def title(x,y,line,pt,color='#E8F0F7'):
        d.text((x,y),line,fill=color,font=ImageFont.truetype(font,pt))
    title(28,15,'Los Angeles I   |   Bow waterline',34)
    title(29,56,'Player V4 compared with the reconstructed V5',21,'#C0D2E2')
    for x,label in [(29,'Before'),(811,'After')]:
        title(x,101, 'V4' if label=='Before' else 'V5',24)
        for y,view,dx,dy in [(136,'bow_side',760,260),(426,'bow_quarter',760,312)]:
            im=Image.open(folder/f'{label}_{view}.png').convert('RGB')
            size=im.size
            if view=='bow_quarter':
                im=im.crop((int(.185*size[0]),int(.09*size[1]),size[0],size[1]))
            im.thumbnail((dx,dy),Image.Resampling.LANCZOS)
            panel.paste(im,(x+(dx-im.width)//2,y+(dy-im.height)//2))
    title(31,401,'Side view',18,'#C0D2E2');title(31,741,'Bow quarter',18,'#C0D2E2')
    panel.save(OUT/'Los_Angeles_I_V5_Bow_Comparison.png',optimize=True)


if __name__=='__main__':main()
