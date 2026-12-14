import os
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from build_v37 import B, D, MODEL, PROFILE, SNAPSHOT, SOURCE, digest, json, load_run_inputs, np, read, sh, track_surfaces, write_json
from PIL import Image, ImageDraw, ImageFont

IMAGE = D/'Grozovoi_V37_Outer_Cap_Rails.png'
FONT = 'C:/Windows/Fonts/msyh.ttc'
EDGE, DECK, NEW, OLD, SAMPLE = '#6A8999', '#DBE7EF', '#095E9E', '#B07849', '#BC3B3B'


def render_panel(draw, start, text, run, window, parts, old, after, groups):
    x,y = start
    z0,z1,u0,u1 = window
    side = run['side']
    poly,_,_ = track_surfaces(run,parts,groups)
    inner = B.outline(B.triangles(parts,run['floor']))
    zspan,uspan = z1-z0,u1-u0
    s = min(1032/zspan,142/uspan)
    off = (1066-s*zspan)/2

    def pixel(xz):
        pts = np.array(xz)
        return list(zip(x+off+s*(pts[:,1]-z0),y+30+(.5*(142-s*uspan))+s*(u1-side*pts[:,0])))

    draw.rounded_rectangle([x,y,x+1066,y+187],radius=6,fill='#FCFDFE')
    draw.text((x+12,y+6),text,font=ImageFont.truetype(FONT,17),fill='#153145')
    crop = sh.box(min(side*u0,side*u1),z0,max(side*u0,side*u1),z1)
    for shape,color in ((poly,'#A6B9C5'),(inner,DECK)):
        for p in sh.get_parts(shape.intersection(crop)):
            if p.geom_type=='Polygon':
                draw.polygon(pixel(p.exterior.coords),fill=color)
    for line in sh.get_parts(poly.boundary.intersection(crop)):
        if line.geom_type=='LineString':
            draw.line(pixel(line.coords),fill=EDGE,width=2)
    for data,color in ((old,OLD),(after,NEW)):
        xy = B.profiles(run,data)[:,[0,2]]
        for line in sh.get_parts(B.LineString(xy).intersection(crop)):
            if line.geom_type!='LineString':
                continue
            pts = pixel(line.coords)
            if color==NEW:
                draw.line(pts,fill=color,width=4,joint='curve')
            else:
                pix = B.LineString(pts)
                for v in range(0,int(pix.length),18):
                    a,c = pix.interpolate(v),pix.interpolate(min(v+10,pix.length))
                    draw.line((a.coords[0],c.coords[0]),fill=color,width=3)
    if PROFILE in run['ids']:
        coords = np.array([B.end_profiles(parts[PROFILE],d)[0] for d in (-1,1)])[:,[0,2]]
        section = B.LineString(coords).intersection(crop)
        if section.geom_type=='LineString' and not section.is_empty:
            draw.line(pixel(section.coords),fill=SAMPLE,width=4)
    draw.line((x+16,y+173,x+16+s*.5,y+173),fill=EDGE,width=2)
    draw.text((x+22+s*.5,y+164),'0.5 m',font=ImageFont.truetype(FONT,12),fill='#365064')


def preview():
    _,_,base,older,groups,runs = load_run_inputs()
    _,_,parts = read(MODEL)
    image = Image.new('RGB',(1100,865),'#E8EEF3')
    d = ImageDraw.Draw(image)
    d.text((16,12),'雷暴 V37  按手工样件校准舷侧栏杆',font=ImageFont.truetype(FONT,27),fill='#153145')
    keys = [('V37 栏杆',NEW),('V36 原栏杆',OLD),('手工样件',SAMPLE),('船侧勾边',EDGE),('内侧铺板',DECK)]
    for j,(title,color) in enumerate(keys):
        x = 17+171*j
        d.line((x,63,x+31,63),fill=color,width=4)
        d.text((x+38,51),title,font=ImageFont.truetype(FONT,16),fill='#365064')
    panels = [(5,'右舷红样件与相邻栏杆',(26.05,34.3,6.05,6.85)),
              (4,'左舷对应段',(26.05,34.3,6.05,6.85)),
              (2,'右舷中段',(-23.,-13.,6.35,6.85)),
              (5,'右舷舰艏上扬段',(46.,55.2,4.0,5.75))]
    for row,(i,title,window) in enumerate(panels):
        render_panel(d,(17,85+194*row),title,runs[i],window,base,older,parts,groups)
    image.save(IMAGE,optimize=True)


def deliver():
    audit_path = D/'Verification.json'
    report = json.loads(audit_path.read_text('utf-8'))
    target = SOURCE.with_name(MODEL.name)
    input_hash, output_hash = report['input_sha256'],report['sha256']
    assert all(not r['visible_intersections'] for r in report['runs'])
    assert digest(SOURCE)==digest(SNAPSHOT)==input_hash and digest(MODEL)==output_hash
    preview()
    if not target.exists():
        with NamedTemporaryFile(dir=target.parent,prefix='.Grozovoi_V37_',suffix='.tmp',delete=False) as f:
            tmp = target.parent/f.name
            f.write(MODEL.read_bytes())
            f.flush()
            os.fsync(f.fileno())
        try:
            assert digest(SOURCE)==input_hash and digest(tmp)==output_hash
            tmp.rename(target)
        finally:
            tmp.unlink(missing_ok=True)
    assert target.read_bytes()==MODEL.read_bytes()
    install = D/'Installation.json'
    write_json(install,{'input':str(SOURCE),'target':str(target),'input_sha256':input_hash,
                        'sha256':output_hash,'game_load_checked':False})
    files = [MODEL,SNAPSHOT,audit_path,IMAGE,install,D/'build_v37.py',D/'deliver_v37.py']
    manifest = D/'Manifest.json'
    write_json(manifest,{'model_sha256':output_hash,'files_sha256':{p.name:digest(p) for p in files}})
    archive = D/'Grozovoi_V37_Delivery.zip'
    with ZipFile(archive,'w',compression=ZIP_DEFLATED,compresslevel=8) as z:
        for p in (*files,manifest):
            z.write(p,p.name)
    with ZipFile(archive) as z:
        assert z.testzip() is None
        assert all(p.read_bytes()==z.read(p.name) for p in (*files,manifest))
    print(target,output_hash,digest(archive),flush=True)


if __name__=='__main__':
    deliver()
