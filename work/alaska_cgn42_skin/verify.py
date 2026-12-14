from thin import (
    BLUE, D, FAMILY, INPUT, LIMIT, LIVE, MODEL, PREVIOUS, RAIL_COLOR, STOCK, Ship,
    blue_surface, digest, groups, ids, json, load, mass_table, meshes, model,
    native, np, terminal, xml_xyz,
)
from decals import BACK_IN, FACE_OUT, ORIGIN, silhouette, structural_skin
from revise import Image, ImageDraw, MARKS, as_report, bytes_color, render_view, rows, signature
from scipy.spatial import cKDTree
from shapely.geometry import MultiPoint
from shapely.ops import unary_union
from PIL import ImageOps
import trim


def depth_at(triangles, xy):
    a,c,d = np.moveaxis(triangles,1,0)
    u,v = c-a,d-a
    det = u[:,0]*v[:,1]-u[:,1]*v[:,0]
    keep = abs(det)>1e-8
    u,v,a,det = [f[keep] for f in (u,v,a,det)]
    disp = xy[:,None]-a[None,:,:2]
    j = (disp[...,0]*v[:,1]-disp[...,1]*v[:,0])/det
    k = (u[:,0]*disp[...,1]-u[:,1]*disp[...,0])/det
    # The game rounds local vertices and rotation independently at saved seams.
    tol = .000004
    on = (j>=-tol)&(k>=-tol)&(j+k<=1+tol)
    z = a[:,2]+j*u[:,2]+k*v[:,2]
    found = np.max(np.where(on,z,-np.inf),axis=1)
    assert np.isfinite(found).all(),xy[~np.isfinite(found)]
    return found


def paint_check(b,p,actual,details,reference):
    records = {}
    for side,marks in MARKS.items():
        s = structural_skin(b)[...,[2,1,0]].copy()
        s[...,:2] -= ORIGIN
        s[...,2] *= side
        seams = [[],[]]
        min_out,max_out,max_thickness,max_outline = np.inf,0.,0.,0.
        projected = {}
        for black,white in marks:
            w = silhouette(b,reference[white])
            k = silhouette(b,reference[black]).difference(w)
            for inst,outline in ((black,k),(white,w)):
                row = next(r for r in details if r['original']==inst)
                caps = []
                for i in row['parts']:
                    part = p[i]
                    assert part.get('id')=='701' and part.get('ignorePhysics')=='true'
                    assert part.find('color').get('hex')==row['color']
                    v = native.mesh(part)[0]
                    z = v[:,[2,1]]-ORIGIN
                    h = side*v[:,0]-depth_at(s,z)
                    outside = h>0
                    assert outside.sum()==4
                    assert max(abs(h[outside]-FACE_OUT))<.000015,(i,h)
                    assert max(abs(h[~outside]+BACK_IN))<.00005,(i,h)
                    front,rear = v[outside],v[~outside]
                    pair = np.linalg.norm(front[:,None,1:]-rear[None,:,1:],axis=2).argmin(1)
                    thickness = np.linalg.norm(front-rear[pair],axis=1)
                    max_thickness = max(max_thickness,float(thickness.max()))
                    min_out,max_out = min(min_out,float(h[outside].min())),max(max_out,float(h[outside].max()))
                    seams[0].extend(front)
                    seams[1].extend(rear)
                    caps.append(MultiPoint(z[outside]).convex_hull)
                final = unary_union(caps)
                error = outline.symmetric_difference(final).area
                assert error<1e-5,(side,inst,error)
                assert final.buffer(.0001).covers(outline) and outline.buffer(.0001).covers(final)
                max_outline = max(max_outline,error)
                projected[inst] = np.concatenate([actual[i].reshape(-1,3) for i in row['parts']])
        v4,v2=[(projected[white][:,2]*side) for _,white in marks]
        assert v4.max()<v2.min()
        max_seam = 0.
        for v in map(np.asarray,seams):
            close = cKDTree(v[:,1:]).query_pairs(.00005,output_type='ndarray')
            if len(close):
                a,c = v[close].transpose(1,0,2)
                max_seam = max(max_seam,float(np.linalg.norm(a-c,axis=1).max()))
        assert max_seam<=.001 and max_thickness<.00301
        records[str(side)] = dict(min_exterior_mm=min_out*1000,max_exterior_mm=max_out*1000,
                                  max_thickness_mm=max_thickness*1000,shared_vertex_max_mm=max_seam*1000,
                                  silhouette_area_error_m2=max_outline,visible='42')
    return records


def rails_check(b,p,data):
    outline,station,roof = blue_surface(b)
    ends = {-1:terminal(b,-1),1:terminal(b,1)}
    cross = []
    min_embed,max_embed,route = np.inf,0.,0.
    for row in data:
        a,c = np.asarray(row['ends'])
        side = int(np.sign(a[0]))
        if row['label']=='deck edge':
            assert np.linalg.norm(a-ends[side])<1e-6
            ends[side] = c
        else:
            cross.append((a,c))
        route += float(np.linalg.norm(c-a))
        i = row['id']
        q = p[i]
        assert q.get('id')==str(FAMILY[row['spans']]) and q.find('color').get('hex')==RAIL_COLOR
        verts = b.local[int(q.get('id'))]
        low = verts[verts[:,1]<.001]
        feet = (low*xml_xyz(q.find('scale')))@native.rotation(q.find('rotation')).T+xml_xyz(q.find('position'))
        assert outline.contains(MultiPoint(feet[:,[0,2]]))
        embed = np.interp(feet[:,2],station,roof)-feet[:,1]
        min_embed,max_embed = min(min_embed,float(embed.min())),max(max_embed,float(embed.max()))
    last = ends[-1]
    for a,c in cross:
        assert np.linalg.norm(a-last)<1e-6
        last = c
    assert np.linalg.norm(last-ends[1])<1e-6
    assert min_embed>.015 and max_embed<.033
    assert all(p[i].find('color').get('hex')=='50565A' for i in BLUE)
    return dict(new=len(data),covered_m=route,deck_ids=list(BLUE),min_post_embed_mm=min_embed*1000,
                max_post_embed_mm=max_embed*1000)


def preview(before,old,after,new):
    views = [
        ('Forward raised deck',[.37,1,.14],[0,10.9,54.7],[11.7,9.6],34),
        ('Starboard 42 | oblique',[1,.12,.57],[4.5,8.8,90.7],[5.0,2.65],77),
        ('Port 42 | oblique',[-1,.12,.57],[-4.5,8.8,90.7],[5.0,2.65],77),
    ]
    panels = []
    for parts,actual in ((before,old),(after,new)):
        t = np.concatenate(list(actual.values()))
        colors = np.concatenate([np.tile(bytes_color(parts[i]),(len(q),1)) for i,q in actual.items()])
        panels.append([ImageOps.mirror(render_view(t,colors,np.array(eye),np.array(center),half,px))
                       for _,eye,center,half,px in views])
    width = max(im.width for im in panels[0])
    im = Image.new('RGB',(2*width+8,sum(a.height+24 for a in panels[0])),'#18202B')
    draw = ImageDraw.Draw(im)
    level = 0
    for j,(name,*_) in enumerate(views):
        for col,version in enumerate(('Input','V4.3')):
            x = col*(width+8)
            draw.text((x+8,level+5),f'{version} | {name}',fill='white')
            im.paste(panels[col][j],(x,level+22))
        level += panels[0][j].height+24
    im.save(D/'Preview.png')


def verify():
    model.INPUT,model.STOCK = INPUT,STOCK
    trim.D = D
    b = Ship()
    t,p = load(MODEL)
    _,ref = load(PREVIOUS/'input.na')
    doc = json.loads((D/'Build.json').read_text('utf-8'))
    assert digest(MODEL)==doc['model_sha256']
    assert digest(INPUT)==digest(LIVE)==doc['input_sha256']
    assert len(p)==doc['parts']<=LIMIT
    new,changed,removed = [set(map(int,doc[k])) for k in ('added','changed','removed')]
    assert p.keys()-b.old.keys()==new and b.old.keys()-p.keys()==removed
    assert {i for i in p.keys()&b.old.keys() if signature(p[i])!=signature(b.old[i])}==changed
    final_groups = groups(t.find('ship'))
    assert final_groups.keys()==b.groups.keys()
    for name,old in b.groups.items():
        given = [i for i in ids(old) if i not in removed]
        given += [int(i) for i,r in doc['added'].items() if r['group']==name]
        assert ids(final_groups[name])==given and set(given)<=p.keys()
    n701 = 0
    for i,q in p.items():
        if q.get('id')=='701':
            v,f = native.mesh(q)
            a,c,d = np.moveaxis(v[f[:2]],1,0)
            assert np.cross(c-a,d-a)[:,2].min()>0
            assert v[:4,2].mean()>v[4:,2].mean()
            n701 += 1
    actual = meshes(p,b.stock)
    rails = rails_check(b,p,doc['details']['rails'])
    paint = paint_check(b,p,actual,doc['details']['digits'],ref)
    hydro = as_report(rows(p,mass_table(p),[]))
    assert hydro==doc['evidence']['hydro']['after']
    preview(b.old,b.mesh,p,actual)
    result = dict(sha256=digest(MODEL),input_sha256=digest(INPUT),parts=len(p),
                  game_load='Unverified',verified_701=n701,rails=rails,digits=paint,
                  paint_parts=sum(len(r['parts']) for r in doc['details']['digits']),hydro=hydro)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    verify()
