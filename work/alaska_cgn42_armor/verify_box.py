from collections import Counter

from armor_box import (
    BASE_PAINT, D, FRONT, HIGH, INPUT, LEFT, LIMIT, LIVE, LOW, MODEL, REAR, RIGHT,
    STOCK, digest, ids, json, load, model, native, np, rows, as_report,
    mass_table,
)
from upgrade import groups, signature
from revise import Image, ImageDraw, render_view
from shapely.geometry import LineString
from shapely.ops import polygonize, unary_union
from PIL import ImageFont, ImageOps
import trim

COLORS = {152:(113,160,190),175:(222,171,90),200:(223,104,91)}


def cut(t,station):
    vertices,ix = np.unique(t.reshape(-1,3),axis=0,return_inverse=True)
    hits = {}
    lines = []
    for tri in ix.reshape(-1,3):
        p = []
        for i,j in zip(tri,np.roll(tri,-1)):
            key = tuple(sorted((i,j)))
            a,c = vertices[list(key)]
            if (a[2]<station)!=(c[2]<station):
                if key not in hits:
                    hits[key] = (a+(c-a)*(station-a[2])/(c[2]-a[2]))[:2].round(8)
                p.append(hits[key])
        if len(p)==2 and np.linalg.norm(p[0]-p[1])>1e-8:
            lines.append(LineString(p))
    return unary_union(list(polygonize(lines)))


def seam(q,v):
    return float(np.linalg.norm(q-v,axis=1).max())


def joined_section(mesh_segments,station):
    # Ignore submillimetre round-trip discrepancies after matching the actual 3D seams.
    sections = [cut(t,station).buffer(.00005,join_style='mitre') for t in mesh_segments]
    return unary_union(sections).buffer(-.00005,join_style='mitre')


def section_data(report, armor_meshes):
    bands = report['bands']
    smallest_cavity = np.inf
    for b in bands:
        side_l,side_r = (b['sides']['lower'],b['sides']['upper'])
        pieces = [*side_l,*side_r,b['floor'],b['roof']]
        tri = [armor_meshes[i][0][armor_meshes[i][1]] for i in pieces]
        rear = max(armor_meshes[i][0][REAR,2].max() for i in pieces)
        fore = min(armor_meshes[i][0][FRONT,2].min() for i in pieces)
        assert rear<fore
        for station in np.linspace(rear+(fore-rear)*.13,fore-(fore-rear)*.13,5):
            xsec = joined_section(tri,station)
            assert xsec.geom_type=='Polygon' and len(xsec.interiors)==1,(station,xsec.geom_type)
            ring = np.asarray(xsec.interiors[0].coords)
            assert ring[:,0].min()<-4.5 and ring[:,0].max()>4.5
            area = .5*abs(np.sum(ring[:-1,0]*ring[1:,1]-ring[:-1,1]*ring[1:,0]))
            smallest_cavity = min(smallest_cavity,area)
    return float(smallest_cavity)


def closed_bulkheads(report,mesh):
    records = []
    parts = {int(i):r for i,r in report['added'].items()}
    for b in report['bands']:
        halves = b['bulkheads']
        if not halves:
            continue
        assert len(halves)==2
        tag = parts[halves[0]]
        direction = 1 if tag['fore'] else -1
        plane = FRONT if direction>0 else REAR
        v0,v1 = [mesh[i][0] for i in halves]
        z = []
        biggest = 0.
        for positive in (-1,1):
            col = 1 if positive>0 else 0
            lower = mesh[b['sides']['lower'][col]][0]
            upper = mesh[b['sides']['upper'][col]][0]
            # Match the rim of the exposed end cut to the inner skin.
            inside = LEFT if positive>0 else RIGHT
            side = plane[np.isin(plane,inside)]
            outer = side^1
            biggest = max(biggest,seam(lower[side],v0[outer]),
                                 seam(upper[side],v1[outer]))
        assert biggest<.001
        for v in (v0,v1):
            z.append(v[plane,2].mean())
        ts = np.concatenate([mesh[i][0][mesh[i][1]] for i in halves])
        for v in (v0,v1):
            q = v[plane]
            for height in (.2,.52,.8):
                a = q[0]*(1-height)+q[2]*height
                c = q[1]*(1-height)+q[3]*height
                for width in (.12,.25,.50,.80,.88):
                    p = (1-width)*a+width*c
                    p[2] -= direction*.35
                    h = native.ray_hits(p,[0,0,direction],ts)
                    assert len(h)>=2,(tag,p)
        records.append(dict(end=tag['end'],direction=direction,z_m=[float(q) for q in z],
                            rim_mm=biggest*1000,armor=tag['armor']))
    assert len(records)==4
    return records


def preview(b,parts,mesh,report):
    armor = set(map(int,report['changed']))|set(map(int,report['added']))
    armor_meshes = {i:mesh[i] for i in armor}
    bg = (24,32,43)
    out = Image.new('RGB',(1320,880),bg)
    draw = ImageDraw.Draw(out)
    regular = ImageFont.truetype('C:/Windows/Fonts/segoeui.ttf',17)
    title = ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf',22)
    meshes = []
    for ids_,eye,center,half,scale in (
        (armor,[1.,.15,.03],[0,3,-7],[84.,11.],7.65),
        ([i for i in armor if not (report['added'].get(str(i),{}).get('kind')=='roof'
                                   or armor_meshes[i][0][:,0].mean()>7.)],
         [1.,.62,.41],[0,3,-5],[81.,17.],7.95),
    ):
        t = np.concatenate([armor_meshes[i][0][armor_meshes[i][1]] for i in ids_])
        c = np.concatenate([np.tile(COLORS[int(parts[i].find('armor').get('value'))],(len(armor_meshes[i][1]),1)) for i in ids_])
        meshes.append(ImageOps.mirror(render_view(t,c,np.array(eye),np.array(center),half,scale)))
    draw.text((24,12),'USS CGN-42 Alaska  /  ARMOUR BOX',font=title,fill='white')
    draw.text((24,49),'Side view | same outer plating surface',font=regular,fill='white')
    out.paste(meshes[0],(20,73))
    draw.text((24,250),'Cutaway | roof and near-side wall omitted for inspection',font=regular,fill='white')
    out.paste(meshes[1],(8,277))
    draw.text((24,569),'Transverse section at Z = +29 m | launcher compartment',font=regular,fill='white')
    b1 = next(x for x in report['bands'] if x['z_lo']<29<x['z_hi'])
    piece_ids = [*b1['sides']['lower'],*b1['sides']['upper'],b1['roof'],b1['floor']]
    section = joined_section([mesh[i][0][mesh[i][1]] for i in piece_ids],29)
    transform = lambda xy:[(655+x*43,836-y*43) for x,y in xy]
    draw.polygon(transform(section.exterior.coords),fill=COLORS[200])
    for inner in section.interiors:
        draw.polygon(transform(inner.coords),fill=bg)
    for j,(m,c) in enumerate(COLORS.items()):
        x=252+j*310
        draw.rectangle((x,843,x+31,862),fill=c)
        draw.text((x+41,840),f'{m} mm',font=regular,fill='white')
    out.save(D/'Armor_Preview.png')


def verify():
    bfile = json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(LIVE)==digest(INPUT)==bfile['input_sha256'] and digest(MODEL)==bfile['sha256']
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = model.Ship()
    doc,p = load(MODEL)
    _,ref = load(BASE_PAINT)
    added = set(map(int,bfile['added']))
    changed = set(map(int,bfile['changed']))
    assert p.keys()-b.old.keys()==added and not b.old.keys()-p.keys()
    assert {i for i in b.old if signature(p[i])!=signature(b.old[i])}==changed
    assert len(p)==bfile['parts']<=LIMIT
    new_groups = groups(doc.find('ship'))
    assert new_groups.keys()==b.groups.keys()
    for name,g in b.groups.items():
        expected = ids(g)+([i for i in p if i in added] if name=='Topsides' else [])
        assert ids(new_groups[name])==expected
    mesh = {}
    for i,q in p.items():
        if q.get('id')=='701':
            v,f = mesh[i] = native.mesh(q)
            a,c,d = np.moveaxis(v[f[:2]],1,0)
            assert np.cross(c-a,d-a)[:,2].min()>0,i
            assert v[:4,2].mean()>v[4:,2].mean(),i
    last = {}
    max_shell,max_touch = 0.,0.
    grades = Counter()
    launch_bands = []
    for record in bfile['bands']:
        grades[record['armor']] += 1
        if record['armor']==200:
            launch_bands.append(record)
        for tier in ('lower','upper'):
            j = record[tier]
            v0 = native.mesh(b.old[j])[0]
            for i,edge in zip(record['sides'][tier],(LEFT,RIGHT)):
                q,f = mesh[i]
                max_shell = max(max_shell,seam(q[edge],v0[edge]))
                assert p[i].find('color').attrib==ref[j].find('color').attrib
                k=(tier,edge[0])
                if k in last:
                    max_touch = max(max_touch,seam(last[k],q[REAR]))
                last[k] = q[FRONT]
                if tier=='upper':
                    lower_id = record['sides']['lower'][0 if edge[0]==1 else 1]
                    max_touch = max(max_touch,seam(mesh[lower_id][0][HIGH],q[LOW]))
        for kind,tier,edge in (('roof','upper',HIGH),('floor','lower',LOW)):
            panel = mesh[record[kind]][0]
            port,stbd = [mesh[i][0] for i in record['sides'][tier]]
            max_touch = max(max_touch,seam(panel[edge[[0,2]]],stbd[edge[[1,3]]]),
                            seam(panel[edge[[1,3]]],port[edge[[0,2]]]))
            if kind in last:
                max_touch = max(max_touch,seam(last[kind],panel[REAR]))
            last[kind] = panel[FRONT]
        group = [*record['sides']['lower'],*record['sides']['upper'],record['floor'],
                 record['roof'],*record['bulkheads']]
        assert all(p[i].get('ignorePhysics') is None
                   and int(p[i].find('armor').get('value'))==record['armor'] for i in group)
    assert max_shell<.000001 and max_touch<.001,(max_shell,max_touch)
    for i,q in p.items():
        if q.get('id')=='249':
            t = b.mesh[i]
            assert launch_bands[0]['z_lo']<t[...,2].min()<t[...,2].max()<launch_bands[-1]['z_hi']
    spec = mass_table(p)
    hydro = as_report(rows(p,spec,[]))
    assert hydro==bfile['hydro']['after']
    cap = closed_bulkheads(bfile,mesh)
    cavity = section_data(bfile,mesh)
    preview(b,p,mesh,bfile)
    ans = dict(sha256=digest(MODEL),input_sha256=digest(INPUT),parts=len(p),verified_701=len(mesh),
               exterior_vertex_error_mm=max_shell*1000,max_shared_vertex_error_mm=max_touch*1000,
               grade_band_counts=grades,bulkheads=cap,minimum_cavity_m2=cavity,
               sections_with_closed_ring=5*len(bfile['bands']),hydro=bfile['hydro'],game_load='Unverified')
    (D/'Verification.json').write_text(json.dumps(ans,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(ans,ensure_ascii=False))


if __name__=='__main__':
    verify()
