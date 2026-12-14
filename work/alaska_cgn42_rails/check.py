from upgrade import (
    D, FAMILY, INPUT, LIMIT, LIVE, MODEL, RAIL_COLOR, STOCK, ConvexHull, as_report,
    digest, groups, ids, json, load, mass_table, meshes, model, native, np, rows,
    signature, top_deck, verify_numbers, xml_xyz,
)
import trim
from revise import Image, ImageDraw, bytes_color, render_view, samples
from rails import LineString, Polygon, unary_union
from PIL import ImageOps


def clip(p,y,sign):
    out = []
    for a,b in zip(p,np.roll(p,-1,axis=0)):
        keep = (a[1]-y)*sign>=0
        if keep:
            out.append(a)
        if keep!=((b[1]-y)*sign>=0):
            out.append(a+(b-a)*(y-a[1])/(b[1]-a[1]))
    return np.asarray(out)


def footprint(tris, low, high):
    polys = []
    for t in tris:
        q = clip(t,low,1)
        if len(q)<3:
            continue
        q = clip(q,high,-1)
        if len(q)<3:
            continue
        p = Polygon(q[:,[0,2]])
        if p.area>1e-8:
            polys.append(p)
    return unary_union(polys)


def rail_check(b,parts,actual,details):
    station,y,width = top_deck(b)
    report = {}
    deck_em = []
    pitches = []
    for side in (-1,1):
        r = [row for row in details if row['side']==side]
        end = None
        clearance = np.inf
        for rail in r:
            a,c = np.asarray(rail['ends'])
            if end is not None:
                assert np.linalg.norm(a-end)<.000001
            end = c
            n = rail['span_count']
            i = rail['id']
            p = parts[i]
            assert p.get('id')==str(FAMILY[n]) and p.find('color').get('hex')==RAIL_COLOR
            v = b.local[FAMILY[n]]
            feet = v[v[:,1]<.001]
            pos = xml_xyz(p.find('position'))
            scale = xml_xyz(p.find('scale'))
            rot = native.rotation(p.find('rotation'))
            assert abs(scale[1]-.94)<1e-6
            feet = (feet*scale)@rot.T+pos
            depth = np.interp(feet[:,2],station,y)-feet[:,1]
            assert depth.min()>.008 and depth.max()<.040,(rail,depth.min(),depth.max())
            deck_em.extend(depth)
            ew = np.interp(feet[:,2],station,width)
            ew[feet[:,2]>18.407]=7.225
            assert (ew-abs(feet[:,0])).min()>.012
            span = .95 if n==1 else .975
            pitches.extend([span*scale[2],(1. if n>2 else span)*scale[2]])
            if rail['group'] in ('launcher frontage','inset before the mounts','return ahead of the mounts'):
                path = LineString([a[[0,2]],c[[0,2]]]).buffer(.023,cap_style='square')
                ts = actual[i]
                for code in (149,483,1567,1561,1556,1557,1558,1562):
                    f = actual[code]
                    if side*f[...,0].mean()<=0:
                        continue
                    p = footprint(f,ts[...,1].min(),ts[...,1].max())
                    if not p.is_empty:
                        clearance = min(clearance,path.distance(p))
        assert clearance>.025,(side,clearance)
        report[str(side)] = dict(parts=len(r),min_launcher_mesh_clearance_m=float(clearance))
    report.update(min_post_embed_mm=float(min(deck_em)*1000),
                  max_post_embed_mm=float(max(deck_em)*1000),
                  min_pitch_m=float(min(pitches)),max_pitch_m=float(max(pitches)))
    return report


def intersects_mesh(t,v):
    h = native.ray_hits(v,[.389,.729,.57],t)
    count = int(bool(len(h)))+int(np.count_nonzero(np.diff(h)>1e-6))
    return count%2


def shank_check(parts,actual,details):
    results = []
    rng = np.random.default_rng(811)
    for row in details:
        i,h,s = [row[k] for k in ('id','head','seat')]
        p = parts[i]
        assert p.get('id')=='1510' and parts[h].get('id')=='1511'
        q = samples(actual[i],rng,4600)
        v = (q-xml_xyz(p.find('position')))@native.rotation(p.find('rotation'))
        root = q[(v/xml_xyz(p.find('scale')))[:,1]<.22]
        hinge = sum(intersects_mesh(actual[h],a) for a in root)/len(root)
        h = ConvexHull(actual[s].reshape(-1,3)).equations
        seat = (np.max(q@h[:,:3].T+h[:,3],axis=1)<-.002).mean()
        assert hinge>.04 and seat>.10
        results.append(dict(site=row['site'],shank=i,hinge_overlap_fraction=hinge,seat_overlap_fraction=float(seat)))
    return results


def preview(p0,m0,p,m):
    views = [
        ('Starboard railing and launcher passage',[.61,1,-.11],[6,10,19],[30.8,8],22),
        ('Port railing and launcher passage',[-.61,1,-.11],[-6,10,19],[30.8,8],22),
        ('Starboard 42 and bow anchor',[1,.05,.12],[4.5,9,96],[11.3,3.9],42),
        ('Port 42 and anchors',[-1,.05,.12],[-4.5,9,96],[11.3,3.9],42),
        ('Port native shank',[-.83,.30,.55],[-3.2,9.55,98.8],[2.7,1.9],125),
        ('Stem native shank',[.17,.32,1],[0,10.2,105.1],[2.7,1.9],125),
    ]
    panels = []
    for parts,actual in ((p0,m0),(p,m)):
        t = np.concatenate(list(actual.values()))
        c = np.concatenate([np.tile(bytes_color(parts[i]),(len(q),1)) for i,q in actual.items()])
        column = []
        for name,e,o,b,px in views:
            image = render_view(t,c,np.array(e),np.array(o),b,px)
            column.append((name,ImageOps.mirror(image)))
        panels.append(column)
    w = max(im.width for _,im in panels[0])
    out = Image.new('RGB',(2*w+8,sum(im.height+24 for _,im in panels[0])),'#18202B')
    draw = ImageDraw.Draw(out)
    y = 0
    for k,(name,im) in enumerate(panels[0]):
        for index,col in enumerate(panels):
            x = index*(w+8)
            draw.text((x+6,y+5),('Input | ' if index==0 else 'V4.2 | ')+name,fill='white')
            out.paste(col[k][1],(x,y+20))
        y += im.height+24
    out.save(D/'Preview.png')


def check():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    saved,p = load(MODEL)
    doc = json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(MODEL)==doc['model_sha256']
    assert digest(INPUT)==digest(LIVE)==doc['input_sha256']
    assert len(p)==doc['parts']<=LIMIT
    assert p.keys()>=b.old.keys()
    new = set(map(int,doc['added']))
    changed = set(map(int,doc['changed']))
    assert p.keys()-b.old.keys()==new
    assert {i for i,q in b.old.items() if signature(q)!=signature(p[i])}==changed
    made = groups(saved.find('ship'))
    assert made.keys()==b.groups.keys()
    for g,old in b.groups.items():
        membership = ids(made[g])
        assert membership[:len(ids(old))]==ids(old) and set(membership)<=p.keys()
    assert not any(p[i].find('color').get('hex')=='FF0000' for i in doc['evidence']['red_marker_ids'])
    all_701 = 0
    for i,q in p.items():
        if q.get('id')!='701':
            continue
        v,f = native.mesh(q)
        t = v[f[:2]]
        n = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        assert n[:,2].min()>0 and v[:4,2].mean()>v[4:,2].mean(),i
        if i not in new|changed:
            assert np.array_equal(v,native.mesh(b.old[i])[0])
        all_701 += 1
    actual = meshes(p,np.load(STOCK))
    details = doc['details']
    nums = verify_numbers(b,p,actual,doc)
    for mark in nums:
        assert mark.get('embedded_min_mm',mark.get('back_embedded_min_mm'))>0.,mark
        assert mark['face_clear_min_mm']>0.,mark
    rails = rail_check(b,p,actual,details['rails'])
    shanks = shank_check(p,actual,details['shanks'])
    expected = doc['evidence']['hydro']['after']
    hydro = as_report(rows(p,mass_table(p),[]))
    assert hydro==expected
    preview(b.old,b.mesh,p,actual)
    report = dict(sha256=digest(MODEL),input_sha256=digest(INPUT),parts=len(p),
                  game_load='Unverified',verified_701=all_701,rails=rails,original_numbers=nums,
                  stock_shanks=shanks,hydro=hydro)
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    check()
