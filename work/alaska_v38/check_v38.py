import json
from hashlib import sha256

from survey_v38 import D, INPUT, MODEL, STOCK, Image, ImageDraw, bytes_color, groups, ids, load, meshes, native, np, points, render_view, signature, world, xml_xyz
from edges_v36 import DeckEdges
from layout import normals
from hydro_v37 import as_report, rows


def grille_check(b,p,old,mesh,stock):
    raw=points(stock['54']);back=(raw.min(0)+raw.max(0))*.5;back[1]=raw[:,1].max()
    slats=raw[raw[:,1]<-.09]
    result=[]
    for row in b['grilles']:
        i=row['id'];q=p[i];original=old[i];n=np.array(row['outward']);seat=np.array(row['seat'])
        r=native.rotation(q.find('rotation'));r0=native.rotation(original.find('rotation'))
        before=float((-r0[:,1])@n);after=float((-r[:,1])@n)
        depth=float((world(q,back)-seat)@n);front=(world(q,slats)-seat)@n
        assert q.get('id')=='54' and before<-.98 and after>.99999
        assert np.allclose(xml_xyz(q.find('scale')),xml_xyz(original.find('scale')),atol=1e-7,rtol=0)
        assert abs(r[1,0])<1e-6 and r[1,2]>.98
        assert abs(depth+.008)<.001 and front.min()>.035
        assert row['host'] in mesh
        result.append(dict(id=i,host=row['host'],old_facing=before,new_facing=after,
                           backing_embed_m=-depth,min_slats_exposure_m=float(front.min())))
    return result


def mushroom_check(p,old,actual,deck_ids):
    field=DeckEdges(np.concatenate([native.mesh(p[i])[0][native.F[8:10]] for i in deck_ids])).field
    result=[]
    for i,q in p.items():
        if q.get('id')!='1252': continue
        assert signature(q)==signature(old[i]) and native.rotation(q.find('rotation'))[1,1]>.99999
        v=points(actual[i]);foot=v[v[:,1]<v[:,1].min()+.025]
        y=field.y(foot[:,0],foot[:,2]);gaps=foot[:,1]-y
        assert np.isfinite(y).all() and np.min(gaps)<.015 and np.max(gaps)>-.065,(i,gaps)
        result.append(dict(id=i,base_gap_m=float(np.min(gaps))))
    return result


def render(old,p,stock,mesh):
    # Matching views and clipping make the flat backs versus real slats visible.
    views=[('Starboard / exposed louvers',[1,.12,.21],[7,16.1,1],[16,6.5],32),
           ('Aft deckhouse / vents and one-piece lights',[.35,.19,-1],[.7,8.25,-59.5],[10.5,3.55],49),
           ('Bridge / simplified glazing and lights',[.87,.26,.76],[0,22.3,16],[8.5,3.9],49)]
    old_mesh=meshes(old,stock);panels=[]
    for title,eye,center,half,px in views:
        row=[]
        for label,models,geometry in [('V3.7',old,old_mesh),('V3.8',p,mesh)]:
            tris=np.concatenate(list(geometry.values()));cl=np.concatenate([np.tile(bytes_color(models[i]),(len(t),1)) for i,t in geometry.items()])
            ret=render_view(tris,cl,np.array(eye),np.array(center),half,px)
            row.append((label+'  '+title,ret))
        panels.append(row)
    width=max(image.width for row in panels for _,image in row)
    height=sum(max(x.height for _,x in row)+25 for row in panels)
    sheet=Image.new('RGB',(width*2+8,height),'#18202b');paint=ImageDraw.Draw(sheet)
    dy=0
    for row in panels:
        for j,(name,im) in enumerate(row):
            x=j*(width+8);paint.text((x+8,dy+5),name,fill='white');sheet.paste(im,(x,dy+25))
        dy+=max(im.height for _,im in row)+25
    sheet.save(D/'Preview.png')


def verify():
    b=json.loads((D/'Build.json').read_text('utf-8'))
    a,old=load(INPUT);z,p=load(MODEL);stock=np.load(STOCK);m=meshes(p,stock)
    sha=sha256(MODEL.read_bytes()).hexdigest();assert sha==b['model_sha256']
    removed=set(map(int,b['removed']));assert old.keys()-p.keys()==removed and p.keys()<=old.keys()
    changes={i for i in p if signature(p[i])!=signature(old[i])}
    assert changes==set(map(int,b['changed']))
    assert len(p)==b['parts'] and a.find('ship').find('partGroups') is not None
    ga,gz=groups(a.find('ship')),groups(z.find('ship'));assert ga.keys()==gz.keys()
    for label,g in ga.items():
        assert ids(gz[label])==[i for i in ids(g) if i not in removed]
    assert all(p[r['id']].get('id')==str(r['code']) and p[r['id']].get('ignorePhysics')=='true' for r in b['replacements'])
    h=[native.mesh(q)[0] for q in p.values() if q.get('id')=='701'];v=np.array(h)
    fwd=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert fwd.min()>0 and normals(v[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    for i in changes:
        if p[i].get('id')=='701':
            assert np.array_equal(native.mesh(p[i])[0],native.mesh(old[i])[0])
    assert m.keys()==p.keys(),p.keys()-m.keys()
    edge=json.loads((D.parent/'alaska_v37'/'Build.json').read_text('utf-8'))['evidence']['edge_deck_ids']
    grille=grille_check(b,p,old,m,stock);mushrooms=mushroom_check(p,old,m,edge)
    mass=as_report(rows(p,json.loads((D/'MassPrefabs.json').read_text('utf-8'))['parts'],[]))
    assert abs(mass['mass_t']-12000)<.018 and abs(mass['static_waterline_y_m'])<.001
    assert mass==b['hydro']['after']
    result=dict(sha256=sha,parts=len(p),removed=len(removed),changes=len(changes),original_single_piece_replacements=len(b['replacements']),
                louver_grilles=grille,mushroom_vents=mushrooms,hull_701_count=len(v),min_701_forward_m=float(fwd.min()),
                hydro=mass,game_load='Not checked')
    render(old,p,stock,m)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k not in ('louver_grilles',)},ensure_ascii=False))


if __name__=='__main__':
    verify()
