import json
import sys

from build_v45 import B, D, MODEL, digest, np, obj, prefabs, read, write_json
from render_v39 import render, Image, ImageDraw, ImageFont, FONT

DETAIL = D/'Grozovoi_V45_OBJ_Comparison.png'
OVERVIEW = D/'Grozovoi_V45_Deck_Details.png'
HEAD = '#193749'
BG = '#E7EEF4'


def color(part):
    value=part.find('color').get('hex')
    return [int(value[k:k+2],16) for k in (0,2,4)]


def detail_sheet(parts, assets, qa):
    source = obj()
    rows = [
        ('小圆舱盖','rm060_hatch_46'),
        ('大舱盖','rm286_hatch_82'),
        ('蘑菇通风帽','rm221_ventilation_mushroom_16'),
        ('立式通风筒','rm295_ventilation_27'),
        ('双柱系缆桩','rm281_bollard_73'),
        ('导缆器','rm282_fairlead_77'),
        ('卷缆盘','rm291_reel_338'),
        ('消防栓','cm011_fire_fighting_gear_1'),
    ]
    sites = {site['obj']:site for site in qa['sites']}
    sheet = Image.new('RGB',(1324,1432),BG)
    draw = ImageDraw.Draw(sheet)
    draw.text((15,9),'雷暴 V45  甲板舾装与 OBJ ×15  同比例对照',font=ImageFont.truetype(FONT,27),fill=HEAD)
    for j,(title,key) in enumerate(rows):
        x=14+653*(j%2)
        y=54+342*(j//2)
        draw.text((x,y),title,font=ImageFont.truetype(FONT,18),fill=HEAD)
        size=(310,270)
        original=source[key]
        raw=original.reshape(-1,3)
        center=(raw.min(0)+raw.max(0))/2
        span=np.ptp(raw,axis=0).max()*1.48
        colors=[]; t=[]
        for i in sites[key]['mesh_parts']:
            p=parts[i]
            v,f=B.world_mesh(p,assets)
            t.extend(v[f]); colors.extend([color(p)]*len(f))
        for k,(tri,paint) in enumerate(((original,np.tile([95,108,118],(len(original),1))),
                                        (np.array(t),np.array(colors)))):
            view=render((tri,paint),(.88,.64,1.23),center,[span,span*size[1]/size[0]],size)
            sheet.paste(view,(x+317*k,y+29))
            draw.text((x+7+317*k,y+305),('OBJ' if k==0 else 'V45'),font=ImageFont.truetype(FONT,15),fill=HEAD)
    sheet.save(DETAIL,optimize=True)


def deck_sheet(parts, assets, qa):
    known={i:p for i,p in parts.items()
           if p.get('isCustomPart')!='true' and p.get('id') in assets.keys()|{'0','701'}}
    values=[]
    for p in known.values():
        v,f = B.world_mesh(p,assets)
        if v[:,1].max() > 2.8:
            values.append((v[f],v.min(0),v.max(0),color(p)))
    views=[
        ('舰艏主甲板', (.76,1.44,.57), [0.,5.1,55.7], [16.1,8.27], [-6.2,2.9,45.5],[6.2,10,66.5]),
        ('舰桥前部平台与通风帽', (1.03,1.45,.60), [.3,5.7,35.8], [15.1,7.75], [-6.5,3,26.5],[6.5,11,45.5]),
        ('右舷中部卷盘和消防栓', (1.4,1.4,.63), [2.,4.5,16.8], [16.5,8.47], [-2,3,8],[7,10,26]),
        ('左舷中部与后平台', (-1.30,1.33,-.54), [-2.,4.2,-15.2], [17.5,9.0], [-7,2.9,-23],[2,9,-5]),
        ('后甲板卷盘、通风帽和系缆桩', (-.59,1.43,-.79), [0.,4.25,-47.4], [19.2,9.86], [-6.6,2.9,-55.8],[6.6,9,-38]),
        ('艉尖舱盖与导缆器', (.44,1.6,-.77), [0.,3.9,-61.0], [16.4,8.42], [-6.4,2.9,-68.3],[6.4,8,-52.9]),
    ]
    size=(702,360)
    sheet=Image.new('RGB',(1438,1243),BG)
    draw=ImageDraw.Draw(sheet)
    draw.text((13,9),f"雷暴 V45  甲板舾装  {qa['parts']:,} 件",font=ImageFont.truetype(FONT,26),fill=HEAD)
    for k,(title,eye,center,span,lo,hi) in enumerate(views):
        x,y=11+(k%2)*713,51+(k//2)*396
        tri=[]; paint=[]
        for t,l,h,c in values:
            if np.all((h>=lo)&(l<=hi)):
                q=t[np.all((t.max(1)>=lo)&(t.min(1)<=hi),axis=1)]
                tri.extend(q);paint.extend([c]*len(q))
        draw.text((x,y),title,font=ImageFont.truetype(FONT,18),fill=HEAD)
        sheet.paste(render((np.array(tri),np.array(paint)),eye,np.array(center),span,size),(x,y+25))
    sheet.save(OVERVIEW,optimize=True)
    return sorted({p.get('id') for i,p in parts.items() if i not in known},key=int)


def preview():
    qa=json.loads((D/'Verification.json').read_text('utf-8'))
    assert digest(MODEL)==qa['sha256']
    _, _, parts=read(MODEL)
    assets=prefabs()
    detail_sheet(parts,assets,qa)
    skipped=deck_sheet(parts,assets,qa)
    write_json(D/'Preview.json',{'sha256':qa['sha256'], 'images':{
        f.name:digest(f) for f in (DETAIL,OVERVIEW)}, 'unrendered_wrapper_codes':skipped})


if __name__=='__main__':
    preview()

