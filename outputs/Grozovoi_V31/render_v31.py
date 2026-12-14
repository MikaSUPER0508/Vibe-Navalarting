from build_v31 import *
from PIL import Image, ImageDraw, ImageFont
import review_v8 as W

PREVIEW = D/'Grozovoi_V31_Funnel_Crowns.png'
WIDTH=490
GUTTER=9
BG=(23,30,41)


def scene(parts,ids):
    triangles=[]
    colors=[]
    for i in ids:
        e=parts[i]
        v,f=N.mesh(e)
        rgb=W.B.preview.color(e.find('color').get('hex'))
        triangles.extend(v[f])
        colors.extend([rgb]*len(f))
    return np.asarray(triangles),np.asarray(colors)


def tile(model, eye, center, span):
    im,depth=W.raster(model,W.view(eye,center,span),145)
    rgb=np.array(im)
    rgb[~np.isfinite(depth)]=[186,198,208]
    im=Image.fromarray(rgb)
    return im.resize((WIDTH,round(WIDTH*im.height/im.width)),Image.Resampling.LANCZOS)


def render():
    report=json.loads((D/'Build.json').read_text('utf-8'))
    _,before,_=R.read(BASE)
    _,after,_=R.read(MODEL)
    _,petro,_=R.read(REF)
    old_ref=list(HUB_IDS+SPOKE_IDS+FOOT_IDS)
    ref_nodes=np.concatenate([rod_ends(petro[i]) for i in old_ref])
    ref_center=(ref_nodes.min(0)+ref_nodes.max(0))*.5
    ref_scene=scene(petro,old_ref)
    w_font='C:/Windows/Fonts/arial.ttf'
    tag=ImageFont.truetype(w_font,19)
    heading=ImageFont.truetype(w_font,27)
    labels=[]
    rows=[]
    for (key,crown), name, eye in zip(report['crowns'].items(),('Fore','Aft'),
                                     ([.18,1.,-.38],[-.39,1.,-.55])):
        axis=crown['axis']
        context=crown['base_wall_ids']+crown['base_baffle_ids']+crown['base_floor_ids']
        center=world([0,10.91,-.035],axis)
        src=V.source(key)
        src_local=local(src,axis)
        shade=np.where((src_local[:,:,1].mean(1)>10.49)[:,None],
                       [61,67,74],[100,112,122])
        obj=(src,shade)
        repl=crown['hub']+[r[k] for r in crown['radials'] for k in ('radial','seat')]
        geometry=[obj,scene(before,context+crown['old_bars']),scene(after,context+repl)]
        tiles=[tile(g,eye,center,[3.55,2.82]) for g in geometry]
        titles=[name+' / OBJ x15',name+' / V30',name+' / V31']
        labels.extend(titles)
        rows.append((titles,tiles))
    first=next(iter(report['crowns'].values()))
    last=list(report['crowns'].values())[-1]
    titles=['Petro / measured crown frame','V31 / forward crown detail','V31 / aft crown detail']
    render_items=[tile(ref_scene,[.11,1.,-.35],ref_center,[3.55,2.82])]
    for crown,eye in zip((first,last),([.54,1.,-.44],[-.48,.95,-.49])):
        center=world([0,10.93,-.035],crown['axis'])
        context=crown['base_wall_ids']+crown['base_baffle_ids']+crown['base_floor_ids']
        repl=crown['hub']+[r[k] for r in crown['radials'] for k in ('radial','seat')]
        render_items.append(tile(scene(after,context+repl),eye,center,[2.82,2.24]))
    labels.extend(titles)
    rows.append((titles,render_items))
    height=rows[0][1][0].height
    final=Image.new('RGB',(32+3*WIDTH+2*GUTTER,54+3*(height+39)),BG)
    pen=ImageDraw.Draw(final)
    pen.text((16,14),'Grozovoi V31  /  Funnel crown bracing',font=heading,fill='white')
    y=54
    for labels_row,items in rows:
        for j,(label,im) in enumerate(zip(labels_row,items)):
            x=16+j*(WIDTH+GUTTER)
            pen.text((x+6,y+3),label,font=tag,fill='white')
            final.paste(im,(x,y+29))
        y+=height+39
    final.save(PREVIEW,optimize=True)
    data={'input_sha256':S.digest(BASE),'model_sha256':S.digest(MODEL),
          'obj_sha256':report['obj_sha256'],'petro_sha256':report['petro_sha256'],
          'file':PREVIEW.name,'image_sha256':S.digest(PREVIEW),'views':labels}
    (D/'Preview.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(PREVIEW,flush=True)


if __name__=='__main__':
    render()

