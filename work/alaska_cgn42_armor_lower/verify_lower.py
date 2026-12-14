from trim_lower import D, INPUT, LIVE, MODEL, hull_skin, safe_width
from extend_box import PREVIOUS, SMOKE_T, YELLOW, GRADE, compose
from armor_box import (
    HIGH, LOW, RIGHT, LEFT, FRONT, REAR, digest, ids, json, load, mass_table,
    native, np, rows, as_report,
)
from upgrade import groups, signature
from revise import Image, ImageDraw, render_view
from verify_box import joined_section, seam
from shapely.geometry import Polygon
from PIL import ImageFont, ImageOps

PALETTE = {100:(104,156,198),140:(115,193,165),152:(214,174,100),
           175:(218,153,88),200:(220,104,91)}


def section_row(m,parts,z):
    return joined_section([m[i][0][m[i][1]] for i in parts],z)


def verify_extension(b,p,m,doc):
    previous = json.loads((PREVIOUS/'Build.json').read_text('utf-8'))
    changes = doc['extension']
    assert len(changes)==32
    painted = set()
    delta = 0.
    seams = 0.
    n_closed = 0
    last = {}
    for cell,r in zip(changes,previous['bands']):
        centers = list(cell['existing_lower'])
        run = []
        for layer,band in enumerate(cell['added'],1):
            i = band['original']
            v = native.mesh(b.old[i])[0]
            armor = GRADE[layer] or r['armor']
            if i in YELLOW:
                painted.add(i)
                assert all(p[j].find('color').get('hex')=='702A28' for j in band['side'])
            for j,high,side in zip(band['side'],centers,(LEFT,RIGHT)):
                n,f = m[j]
                delta = max(delta,seam(n[side],v[side]))
                j0 = np.isin(HIGH,side) if layer==1 else np.ones(4,bool)
                seams = max(seams,seam(n[HIGH[j0]],m[high][0][LOW[j0]]))
                k = (layer,int(side[0]))
                if k in last:
                    seams = max(seams,seam(n[REAR],last[k]))
                last[k] = n[FRONT]
            for j in [*band['side'],*band['bulkheads']]:
                assert p[j].find('armor').get('value')==str(armor)
                assert p[j].get('ignorePhysics') is None
            for j in band['bulkheads']:
                info = doc['added'][str(j)]
                face = FRONT if info['fore'] else REAR
                q = m[j][0][face]
                for sign,side_id,side in zip((-1,1),band['side'],(RIGHT,LEFT)):
                    indices = face[np.isin(face,side)]
                    if layer==1:
                        indices = indices[~np.isin(indices,HIGH)]
                    seams = max(seams,seam(m[j][0][indices^1],m[side_id][0][indices]))
                side_normal = np.array([0.,0.,1. if info['fore'] else -1.])
                center = q.mean(0)-.38*side_normal
                h = native.ray_hits(center,side_normal,m[j][0][m[j][1]])
                assert len(h)==2 and h[-1]-h[0]>.195
            centers = band['side']
            run.extend(centers)
        floor = cell['added'][-1]['floor']
        assert p[floor].find('armor').get('value')=='100'
        a = m[floor][0]
        left,right = [m[i][0] for i in centers]
        seams = max(seams,seam(a[LOW[[0,2]]],right[LOW[[1,3]]]),
                    seam(a[LOW[[1,3]]],left[LOW[[0,2]]]))
        if 'floor' in last:
            seams = max(seams,seam(a[REAR],last['floor']))
        last['floor'] = a[FRONT]
        run.extend([floor,cell['previous_floor']])
        rear = max(m[i][0][REAR,2].max() for i in run)
        front = min(m[i][0][FRONT,2].min() for i in run)
        for z in np.linspace(rear+.17*(front-rear),front-.17*(front-rear),5):
            s = section_row(m,run,z)
            assert s.geom_type=='Polygon' and sum(Polygon(r).area>1e-6 for r in s.interiors)==1,(z,s.geom_type)
            n_closed += 1
    assert painted==YELLOW and delta<1e-6 and seams<.001,(painted,delta,seams)
    return dict(verified_closed_sections=n_closed,outer_vertex_max_mm=delta*1000,
                seam_max_mm=seams*1000,grades_by_layer=[[152,175,200],140,140,100])


def verify_funnel(b,p,m,doc):
    info = doc['evidence']['funnel']
    items = info['box']
    assert len(items)==10
    lo,hi = [np.array(info[k]) for k in ('min','max')]
    min_clear = min(np.min(np.array(info['stock_min'])-lo-SMOKE_T),
                    np.min(hi-SMOKE_T-np.array(info['stock_max'])))
    assert min_clear>.099
    for i in info['components']:
        assert signature(b.old[i])==signature(p[i])
    for i in items:
        assert p[i].find('armor').get('value')=='152' and p[i].get('ignorePhysics') is None
    for z in np.linspace(lo[2]+.25,hi[2]-.25,9):
        s = section_row(m,items,z)
        assert s.geom_type=='Polygon' and len(s.interiors)==1
    sections = [m[i][0][m[i][1]] for i in items]
    inside = np.asarray((lo,hi)).mean(0)
    for direction in (*np.eye(3),*-np.eye(3)):
        hits = native.ray_hits(inside,direction,np.concatenate(sections))
        assert len(hits)>=2 and abs(hits.max()-hits.min()-SMOKE_T)<.000001
    old = json.loads((PREVIOUS/'Build.json').read_text('utf-8'))
    ids_ = {i for name in ('Underwater hull','Waterline lower','Waterline','Topsides') for i in ids(b.groups[name])
            if i in b.mesh and b.old[i].get('id')=='701' and i<1320}
    ids_.update(int(i) for i,q in old['added'].items() if q['kind']=='side')
    outer = np.concatenate([b.mesh[i] for i in sorted(ids_)
                            if b.mesh[i][...,2].max()>=lo[2] and b.mesh[i][...,2].min()<=hi[2]])
    margin = min(safe_width(outer,y,z)-hi[0]
                 for y in np.linspace(lo[1],hi[1],25) for z in np.linspace(lo[2],hi[2],25))
    assert margin>.10,margin
    return dict(native_funnels=info['components'],parts=len(items),clearance_m=float(min_clear),
                min_outer_hull_margin_m=float(margin))


def fit_internal(t,v):
    # Both side walls taper linearly on each closed trim volume.
    t = t[(t[...,2].max(1)>=v[:,2].min()-.001)&(t[...,2].min(1)<=v[:,2].max()+.001)]
    margin = np.inf
    for f in np.linspace(0.,1.,25):
        front = v[:4]*(1-f)+v[4:]*f
        for a,c in ((front[0],front[2]),(front[1],front[3])):
            for d in np.linspace(0,1,25):
                x,y,z = (1-d)*a+d*c
                margin = min(margin,safe_width(t,y,z)-abs(x))
    return margin


def verify_hydro(b,p,m,d):
    plan = d['evidence']['trim']
    t = hull_skin(b)
    tank_margin = []
    for i in plan['tanks']:
        v = m[i][0]
        tank_margin.append(fit_internal(t,v))
        assert tank_margin[-1]>.10 and p[i].get('ignorePhysics')=='true'
    block_margin = []
    for i in plan['ballast']:
        v,_ = native.mesh(p[i])
        lo,hi = v.min(0),v.max(0)
        assert p[i].get('ignorePhysics')=='true'
        got = min(safe_width(t,y,z)-max(abs(hi[0]),abs(lo[0]))
                  for y in np.linspace(lo[1],hi[1],5) for z in np.linspace(lo[2],hi[2],31))
        assert got>.10
        block_margin.append(got)
    source = np.array([native.mesh(b.old[i])[0][:,1].min() for i in ids(b.groups['Waterline lower'])
                       if b.old[i].get('id')=='701'])
    assert abs(np.median(source))<.00001
    result = as_report(rows(p,mass_table(p),[]))
    assert result==plan['after']
    return dict(before=plan['before'],with_armor=plan['with_armor'],after=result,
                min_float_to_hull_m=float(min(tank_margin)),min_ballast_to_hull_m=float(min(block_margin)))


def preview(b,p,m,doc):
    bg = (24,32,43)
    out = Image.new('RGB',(1360,886),bg)
    draw = ImageDraw.Draw(out)
    font = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',18)
    bold = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',23)
    draw.text((29,17),'USS CGN-42 Alaska  /  LOWER BELT AND FUNNEL BOX',font=bold,fill='white')
    keys = []
    previous = json.loads((PREVIOUS/'Build.json').read_text('utf-8'))
    for land in previous['bands']:
        keys.extend([land['sides']['lower'][1],land['sides']['upper'][1]])
    for row in doc['extension']:
        keys.extend(a['side'][1] for a in row['added'])
    colors = np.concatenate([np.tile(PALETTE[int(p[i].find('armor').get('value'))],(len(m[i][1]),1)) for i in keys])
    body = np.concatenate([m[i][0][m[i][1]] for i in keys])
    view = ImageOps.mirror(render_view(body,colors,np.array([1.,.035,.018]),np.array([0,1.5,-6]),
                                       [84.,7.],7.8))
    draw.text((28,62),'Armour belt | grades shown on the preserved outer surface',font=font,fill='white')
    out.paste(view,(25,88))
    for j,(key,c) in enumerate(PALETTE.items()):
        x=112+j*252
        draw.rectangle((x,207,x+25,224),fill=c)
        draw.text((x+35,203),f'{key} mm',font=font,fill='white')
    draw.text((27,251),'Transverse section at Z = +29 m',font=font,fill='white')
    draw.text((720,251),'152 mm funnel enclosure at Z = -22 m',font=font,fill='white')
    k = next(j for j,x in enumerate(previous['bands']) if x['z_lo']<29<x['z_hi'])
    row = doc['extension'][k]
    old = previous['bands'][k]
    hulls = [*old['sides']['lower'],*old['sides']['upper'],old['floor'],old['roof']]
    hulls += [j for a in row['added'] for j in a['side']] + [row['added'][-1]['floor']]
    for i in hulls:
        cut = section_row(m,[i],29.)
        if cut.is_empty:
            continue
        points = [(339+29*x,655-49*y) for x,y in cut.exterior.coords]
        draw.polygon(points,fill=PALETTE[int(p[i].find('armor').get('value'))])
    draw.line((55,655,632,655),fill=(212,220,222),width=1)
    draw.text((49,661),'Y = 0 m',font=font,fill='white')
    f = doc['evidence']['funnel']
    box = [i for i in f['box'] if doc['added'][str(i)]['surface'] not in ('roof','starboard')]
    t = np.concatenate([m[i][0][m[i][1]] for i in box]+[b.mesh[f['components'][0]]])
    c = np.concatenate([np.tile(PALETTE[152],(len(m[i][1]),1)) for i in box]
                       +[np.tile((145,154,159),(len(b.mesh[f['components'][0]]),1))])
    img = ImageOps.mirror(render_view(t,c,np.array([1.,.65,.63]),np.array([0,-1.,-22.]),
                                      [6.5,5.5],46))
    out.paste(img,(718,280))
    draw.text((720,790),'Roof and near side removed in this view',font=font,fill='white')
    out.save(D/'Preview.png')


def verify():
    b,_ = compose()
    doc = json.loads((D/'Build.json').read_text('utf-8'))
    t,p = load(MODEL)
    assert digest(INPUT)==digest(LIVE)==doc['input_sha256'] and digest(MODEL)==doc['sha256']
    n = set(map(int,doc['added']))
    assert p.keys()-b.old.keys()==n and not b.old.keys()-p.keys()
    assert {i for i in b.old if signature(p[i])!=signature(b.old[i])}==set(map(int,doc['changed']))
    actual = groups(t.find('ship'))
    for name,g in b.groups.items():
        full = ids(g)+[i for i in p if i in n and doc['added'][str(i)]['group']==name]
        assert ids(actual[name])==full
    m = {}
    for i,q in p.items():
        if q.get('id')=='701':
            v,f = m[i] = native.mesh(q)
            a,c,d = np.moveaxis(v[f[:2]],1,0)
            assert np.cross(c-a,d-a)[:,2].min()>0 and v[:4,2].mean()>v[4:,2].mean(),i
    result = dict(input_sha256=digest(INPUT),sha256=digest(MODEL),parts=len(p),verified_701=len(m),
                  extension=verify_extension(b,p,m,doc),funnel=verify_funnel(b,p,m,doc),
                  trim=verify_hydro(b,p,m,doc),game_load='Unverified')
    preview(b,p,m,doc)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    verify()
