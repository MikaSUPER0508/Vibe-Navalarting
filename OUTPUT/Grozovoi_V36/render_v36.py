from build_v36 import D, MODEL, SNAPSHOT, LineString, decks, digest, json, np, outline, profiles, read, sh, triangles, write_json
from PIL import Image, ImageDraw, ImageFont

PREVIEW = D / 'Grozovoi_V36_Rail_Placement.png'
FONT = 'C:/Windows/Fonts/msyh.ttc'
NEW, OLD = '#1566A2', '#BB6639'
LAND, RIM, BG = '#DCE6EE', '#8196A6', '#F4F7FA'


def dashed(draw, pts):
    line = LineString(pts)
    for start in range(0,int(line.length),18):
        a = line.interpolate(start)
        b = line.interpolate(min(line.length,start+10))
        draw.line((a.coords[0],b.coords[0]),fill=OLD,width=3)


def view(sheet, dest, label, run, result, base, final, horizontal, xlim, zlim):
    left, top = dest
    width, height = 552, 281
    card = Image.new('RGB',(width,height),BG)
    draw = ImageDraw.Draw(card)
    draw.text((14,8),label,font=ImageFont.truetype(FONT,19),fill='#193445')
    tmp = Image.new('RGB',(width-24,height-59),'#FFFFFF')
    pen = ImageDraw.Draw(tmp)
    shape = outline(triangles(base,run['floor']))
    xl, zl = min(xlim), min(zlim)
    span = np.array([np.ptp(xlim),np.ptp(zlim)])
    if horizontal:
        span = span[::-1]
    scale = float(min((np.array(tmp.size)-10)/span))
    margin = (np.array(tmp.size)-span*scale)/2

    def pixel(p):
        q = np.array(p).reshape(-1,2)-[xl,zl]
        if horizontal:
            q = q[:,::-1]
        return list(map(tuple, q*scale*[1,-1]+[margin[0],tmp.height-margin[1]]))

    crop = sh.box(xl,zl,max(xlim),max(zlim))
    surface = shape.intersection(crop)
    for poly in sh.get_parts(surface):
        if poly.geom_type!='Polygon':
            continue
        pen.polygon(pixel(poly.exterior.coords), fill=LAND)
        for hole in poly.interiors:
            pen.polygon(pixel(hole.coords),fill='#FFFFFF')
    for edge in sh.get_parts(shape.boundary.intersection(crop)):
        if edge.geom_type=='LineString':
            pen.line(pixel(edge.coords),fill=RIM,width=2)
    new_run = run | {'ids': result['ids']}
    for old, nodes in ((True,profiles(run,base)),(False,profiles(new_run,final))):
        route = LineString(nodes[:,[0,2]]).intersection(crop)
        for section in sh.get_parts(route):
            if section.geom_type=='LineString':
                if old:
                    dashed(pen,pixel(section.coords))
                else:
                    pen.line(pixel(section.coords),fill=NEW,width=4,joint='curve')
    card.paste(tmp,(12,36))
    px = max(10,round(scale))
    draw.line((16,height-13,16+px,height-13),fill=RIM,width=2)
    draw.text((22+px,height-24),'1 m',font=ImageFont.truetype(FONT,13),fill='#3D5666')
    data = result['min_median_p95_max_after_m']
    draw.text((width-150,height-24),f'外缘间距中位数 {data[1]*100:.1f} cm',
              font=ImageFont.truetype(FONT,12),fill='#3D5666')
    sheet.paste(card,(left,top))


def render():
    _, ship, base = read(SNAPSHOT)
    _, _, final = read(MODEL)
    audit = json.loads((D/'Verification.json').read_text('utf-8'))
    assert audit['sha256']==digest(MODEL) and audit['input_sha256']==digest(SNAPSHOT)
    groups = {x.get('name'):list(map(int,x.get('ids').split(','))) for x in ship.findall('partGroups/group')}
    runs = list(decks(base,groups))
    panels = [
        (4,'艏甲板左舷',True,(-6.8,-3.0),(32,44.2)),
        (2,'主甲板右舷',True,(4.9,7.1),(-15,-3.2)),
        (0,'艉甲板左舷转角',True,(-6.3,-3.9),(-67.1,-60.0)),
        (1,'后部平台左舷',True,(-3.2,.0),(-39.4,-33.0)),
        (8,'舰桥测距仪平台',False,(-2.9,2.9),(12.6,20.8)),
        (10,'前桅顶平台',True,(-1.0,1.0),(11.3,15.0))]
    sheet = Image.new('RGB',(1148,961),'#E6EDF3')
    draw = ImageDraw.Draw(sheet)
    draw.text((15,11),'雷暴 V36  栏杆外移俯视对照',fill='#193445',font=ImageFont.truetype(FONT,26))
    for idx,(name,color) in enumerate((('V36 栏杆中心线',NEW),('V35 栏杆中心线',OLD),('甲板外缘',RIM))):
        x = 16+180*idx
        draw.line((x,65,x+30,65),fill=color,width=3)
        draw.text((x+38,52),name,fill='#3D5666',font=ImageFont.truetype(FONT,16))
    for j,(i,name,h,x,z) in enumerate(panels):
        view(sheet,(14+(j%2)*568,88+(j//2)*288),name,runs[i],audit['runs'][i],base,final,h,x,z)
    sheet.save(PREVIEW,optimize=True)
    write_json(D/'Preview.json',{'input_sha256':digest(SNAPSHOT),'model_sha256':digest(MODEL),
                                 'file':PREVIEW.name,'image_sha256':digest(PREVIEW)})
    print(PREVIEW,flush=True)


if __name__ == '__main__':
    render()
