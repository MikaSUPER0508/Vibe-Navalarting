from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops
from verify_v4 import *

DARK='#172330'
GRID='#2D4355'
INK='#E8F1F7'
LABEL='#B6CAD9'
REF='#79DAD1'
V3='#E6AB70'
V4='#B0CBEC'
FONT='C:/Windows/Fonts/segoeui.ttf'


def figure(base,overlays,dims,bounds,size,fg):
    x0,x1,y0,y1=bounds
    w,h=size
    span=min((w-35)/(x1-x0),(h-30)/(y1-y0))
    def px(x,y): return (w/2+(x-(x0+x1)/2)*span,h/2-(y-(y0+y1)/2)*span)
    panel=Image.new('RGB',size,'#1D2C3A')
    g=ImageDraw.Draw(panel)
    step=1 if x1-x0<18 else 10
    for x in range(int(x0),int(x1)+1):
        if x%step:continue
        g.line([px(x,y0),px(x,y1)],fill=GRID)
    for y in range(int(y0),int(y1)+1):
        if y%step:continue
        g.line([px(x0,y),px(x1,y)],fill=GRID)
    def mask(tri):
        im=Image.new('L',size,0); draw=ImageDraw.Draw(im)
        for t in tri[:,:,dims]:draw.polygon([px(*p) for p in t],fill=255)
        return im
    panel.paste('#476176',(0,0,w,h),mask(base))
    for t,c in overlays:
        m=mask(t)
        edge=ImageChops.subtract(m.filter(ImageFilter.MaxFilter(3)),m.filter(ImageFilter.MinFilter(3)))
        panel.paste(c,(0,0,w,h),edge)
    return panel


def main():
    by_file=[]
    meta=json.loads((D/'build.json').read_text())
    src=Source(SOURCE)
    for f in (BASE,MODEL):
        ship=ET.parse(f).find('ship')
        parts={int(p.get('instanceId')):p for p in ship.findall('part')}
        g=groups(ship)
        by_file.append((triangles(parts,[i for n in HULL_GROUPS for i in as_ids(g[n])]),
                        triangles(parts,as_ids(g['Sail'])),parts))
    hull3,sail3,p3=by_file[0]
    hull4,sail4,p4=by_file[1]
    old=triangles(p3,meta['old_sail_planes'])
    new=triangles(p4,meta['new_ids']['Sail plane leaves'])
    roots=triangles(p4,meta['new_ids']['Sail plane roots'])
    raw_roots=np.concatenate(src.groups['sail_surfaced_10'][1:3])
    raw_planes=np.concatenate(src.groups['sailplanes_8'])-[.0034404695552849,0,0]
    def part_at(txt,xy,font=20,color=INK):
        d.text(xy,txt,font=ImageFont.truetype(FONT,font),fill=color)
    w,h=1600,1120
    out=Image.new('RGB',(w,h),DARK); d=ImageDraw.Draw(out)
    part_at('Los Angeles I  |  V4', (30,18),36)
    part_at('Hull and sail rebuild from the project OBJ',(32,67),23,LABEL)
    part_at('Hull profile  /  bow to the right', (35,115),23)
    f=figure(hull4,[(hull3,V3),(src.hull,REF)],(2,1),(-55,55,-6.5,7),(1530,197),V4)
    out.paste(f,(35,150))
    part_at('OBJ outline',(35,357),19,REF);part_at('V3 outline',(160,357),19,V3);part_at('V4 shaded',(285,357),19,V4)
    for x,name,assembly,root in [(35,'V3  /  existing planes',np.concatenate([sail3,old]),False),
                                 (815,'V4  /  rebuilt planes',np.concatenate([sail4,new,roots]),True)]:
        part_at(name,(x,430),23)
        part_at('PORT −X         BOW +Z         STARBOARD +X',(x+130,465),18,LABEL)
        f=figure(assembly,[(np.concatenate([raw_roots,raw_planes]),REF)],(0,2),
                 (-5.5,5.5,15.1,24.6),(750,540),V4)
        out.paste(f,(x,500))
        part_at('Teal line follows the original OBJ wings and roots.',(x,1052),19,LABEL)
    out.save(OUT/'Los_Angeles_I_V4_Comparison.png',optimize=True)

    folder=D/'render'
    report=json.loads((folder/'Los_Angeles_I_V4_render.json').read_text())
    assert report['sha256']==digest(MODEL)
    card=Image.new('RGB',(1600,1125),DARK); d=ImageDraw.Draw(card)
    part_at('Los Angeles I  |  V4',(32,15),37)
    part_at('Native NavalArt geometry from the final save',(34,64),22,LABEL)
    def insert(s,rect):
        x,y,w,h=rect
        im=Image.open(folder/f'Los_Angeles_I_V4_{s}.png').convert('RGB')
        im.thumbnail((w,h),Image.Resampling.LANCZOS)
        card.paste(im,(x+(w-im.width)//2,y))
    insert('overview',(32,105,1536,540))
    insert('sail_planes',(32,677,752,404))
    insert('sail_planes_port',(816,677,752,404))
    part_at('Starboard sail plane',(33,1085),21); part_at('Port sail plane',(817,1085),21)
    card.save(OUT/'Los_Angeles_I_V4_Preview.png',optimize=True)


if __name__=='__main__':main()
