from revise import (
    ANCHORS, D, INPUT, LIMIT, LIVE, MARKS, MODEL, STOCK, Image, ImageDraw,
    as_report, bytes_color, component, digest, geometry, groups, ids, json,
    load, mass_table, meshes, model, native, np, render_view, rows, samples,
    signature, unit, xml_xyz,
)
from PIL import ImageOps
from scipy.spatial import ConvexHull


def camera(tri,colors,eye,center,half,px):
    image = render_view(tri,colors,np.array(eye,float),np.array(center,float),half,px)
    return ImageOps.mirror(image)


def preview(parts, actual):
    obj = geometry()[0]
    tris = np.concatenate(list(actual.values()))
    colors = np.concatenate([np.tile(bytes_color(parts[i]),(len(t),1)) for i,t in actual.items()])
    main = component(obj[2],0)
    front = main[(main[...,2].min(1)>88)&(main[...,1].max(1)>7)]
    p = []
    p.append(('Starboard | 42',camera(tris,colors,[1,.04,.10],[4.7,9,96],[11.3,3.7],31)))
    p.append(('Port | 42',camera(tris,colors,[-1,.04,.10],[-4.7,9,96],[11.3,3.7],31)))
    for site,eye,center in (('port',[-.82,.09,.45],[-3,9.5,98.8]),('stem',[0,.16,1],[0,10,105])):
        collar,crown,shank,_ = ANCHORS[site]
        src = [front,component(obj[2],collar),*[component(obj[7],i) for i in (*crown,shank)]]
        palette = [(99,103,103),(76,79,79),(124,116,103),(124,116,103),(137,128,119),(110,104,91)]
        ref = camera(np.concatenate(src),np.concatenate([np.tile(c,(len(t),1))
                     for c,t in zip(palette,src)]),eye,center,[3.45,2.1],101)
        target = camera(tris,colors,eye,center,[3.45,2.1],101)
        p.extend([(f'OBJ | {site} anchor',ref),(f'V4.1 | {site} anchor',target)])
    w = max(p[a][1].width+p[a+1][1].width for a in (0,2,4))+8
    h = sum(p[a][1].height+28 for a in (0,2,4))
    out = Image.new('RGB',(w,h),'#18202B')
    draw = ImageDraw.Draw(out)
    y = 0
    for a in (0,2,4):
        x = 0
        for label,img in p[a:a+2]:
            draw.text((x+8,y+6),label,fill='white')
            out.paste(img,(x,y+24))
            x += img.width+8
        y += p[a][1].height+28
    out.save(D/'Preview.png')


def verifies_numbers(parts,actual):
    for side,marks in MARKS.items():
        view = np.array([side,.04,.10])
        right = unit(np.cross([0,1,0],-view))
        v = []
        for expect, (black,white) in zip(('1161','1159'),marks):
            for i in (black,white):
                p = parts[i]
                m = native.rotation(p.find('rotation'))
                assert (p.get('id'),p.get('ignorePhysics'))==(expect,'true')
                assert m[:,2]@view>.85 and m[:,0]@right<-.85 and m[:,1][1]>.88
                assert np.min(xml_xyz(p.find('scale')))>0
            q = actual[white].reshape(-1,3)@right
            v.append([q.min(),q.max()])
        assert v[1][0]>v[0][1]


def verifies_anchors(doc,parts,actual):
    obj = geometry()[0]
    records = []
    rng = np.random.default_rng(42)
    for info in doc['details']['anchors']:
        seat,crown,shank = [info[k] for k in ('seat','crown','shank')]
        s = info['site']
        src = component(obj[7],ANCHORS[s][2])
        got = native.mesh(parts[shank])[0]
        v = np.unique(src.reshape(-1,3),axis=0)
        e = np.max(np.min(np.linalg.norm(v[:,None]-got[None],axis=2),axis=1))
        assert e<=.001 and parts[crown].get('id')=='1511'
        cm = actual[crown].reshape(-1,3)
        assert cm[:,0].max()<-2.5 if s=='port' else abs(cm[:,0].mean())<.10
        v = samples(actual[shank],rng,2500)
        seat_hull = ConvexHull(actual[seat].reshape(-1,3))
        ns = seat_hull.equations
        inside_seat = float((np.max(v@ns[:,:3].T+ns[:,3],axis=1)<0).mean())
        shank_hull = ConvexHull(got)
        ns = shank_hull.equations
        v = samples(actual[crown],rng,4500)
        inside_shank = float((np.max(v@ns[:,:3].T+ns[:,3],axis=1)<0).mean())
        assert inside_seat>.005 and inside_shank>.005, (s,inside_seat,inside_shank)
        records.append(dict(site=s,stock=1511,shank_vertex_error_mm=e*1000,
                            shank_surface_inside_seat=inside_seat,crown_surface_inside_shank=inside_shank))
    return records


def verify():
    b,p0 = load(INPUT)
    t,p = load(MODEL)
    doc = json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(INPUT)==digest(LIVE)==doc['input_sha256']
    assert digest(MODEL)==doc['model_sha256']
    assert len(p)==doc['parts']==len(p0)+6<=LIMIT
    added = set(map(int,doc['added']))
    assert p.keys()>=p0.keys() and p.keys()-p0.keys()==added
    assert {i for i in p0 if signature(p0[i])!=signature(p[i])}==set(map(int,doc['changed']))
    gs,old_gs = [groups(q.find('ship')) for q in (t,b)]
    assert gs.keys()==old_gs.keys()
    for name,g in gs.items():
        expected = ids(old_gs[name])+([i for i in p if i in added] if name=='Topsides' else [])
        assert ids(g)==expected and set(ids(g))<=p.keys()
    count_701 = 0
    for i,q in p.items():
        if q.get('id')!='701':
            continue
        v,f = native.mesh(q)
        tri = v[f[:2]]
        n = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        assert n[:,2].min()>0 and v[:4,2].mean()>v[4:,2].mean()
        if i not in added:
            assert np.array_equal(v,native.mesh(p0[i])[0])
        count_701 += 1
    actual = meshes(p,np.load(STOCK))
    verifies_numbers(p,actual)
    anchors = verifies_anchors(doc,p,actual)
    hydro = as_report(rows(p,mass_table(p),[]))
    assert hydro==doc['evidence']['hydro']['after']
    preview(p,actual)
    report = dict(sha256=digest(MODEL),parts=len(p),verified_701=count_701,
                  exterior_numbers={'starboard':'42','port':'42'},anchors=anchors,hydro=hydro,
                  game_load='Unverified')
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    verify()
