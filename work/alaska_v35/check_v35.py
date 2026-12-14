from collections import Counter
from hashlib import sha256
import json

from survey_v35 import D, INPUT, MODEL, Image, ImageDraw, groups, ids, load, meshes, native, np
from survey_v34 import bytes_color, render_view
from build_v35 import LIMIT, FRONT
from check_v34 import signature, points, world
from layout import normals
from sculpt import Decks


def repair(data,old,parts):
    evidence=data['evidence']['deck_repair']
    edges={}; errors=[]
    for row in evidence:
        support=row['support']; p=parts[support]
        target=np.array(row['target'])
        v,f=native.mesh(p)
        prior,ff=native.mesh(old[support])
        assert native.volume(v,f)>native.volume(prior,ff)>0
        assert np.array_equal(v[[2,3,6,7]],prior[[2,3,6,7]])
        assert row['deck'] not in parts and p.attrib==old[support].attrib
        errors.append(float(np.linalg.norm(v[list(FRONT)]-target,axis=1).max()))
        for index in ((0,1),(4,5)):
            pair=v[list(index)];z=round(pair[:,2].mean(),5)
            if z in edges:
                errors.append(float(np.linalg.norm(edges[z]-pair,axis=1).max()))
            edges[z]=pair
    for i in (1337,1347):
        v,_=native.mesh(parts[i])
        both=[]
        for ii in ((0,1),(4,5)):
            pair=v[list(ii)];z=round(pair[:,2].mean(),5)
            if z in edges:
                both.append(float(np.linalg.norm(edges[z]-pair,axis=1).max()))
        assert both
        errors.extend(both)
    assert max(errors)<.001,errors
    return dict(removed=[row['deck'] for row in evidence],supports=[row['support'] for row in evidence],
                max_shared_vertex_gap_m=max(errors))


def check_rails(data,parts,stock,deck):
    values=[]
    roof=Decks([native.mesh(parts[i])[0][native.F[8:10]] for i in (1470,1471,1472)])
    for r in data['details']['rails']:
        part=parts[r['id']]; prefab=stock[part.get('id')].reshape(-1,3)
        local=points(prefab[prefab[:,1]<.001].reshape(-1,1,3))
        actual=world(part,local)
        placement=roof if r['fixed_y'] else deck
        surface=placement.y(actual[:,0],actual[:,2])
        assert np.isfinite(surface).all(),r['id']
        intrusion=surface-actual[:,1]
        assert intrusion.min()>-.003,(r['id'],float(intrusion.min()))
        values.extend(intrusion.tolist())
    return dict(count=len(data['details']['rails']),lowest_foot_inset_m=float(min(values)),
                highest_foot_inset_m=float(max(values)))


def manual_zone(data,actual):
    forbidden=data['evidence']['manual_hangar_roof_zone']
    included=[]
    for i,r in data['added'].items():
        v=points(actual[int(i)]);x1,y1,z1=v.max(0);x0,y0,z0=v.min(0)
        if y1>forbidden['y_min'] and z1>forbidden['z_min']+.04 and z0<forbidden['z_max']-.04:
            if x1>forbidden['x_abs_min'] or x0<-forbidden['x_abs_min']:
                included.append(i)
        source=r['source']
        if source and isinstance(source,list) and source[0]==7:
            assert source[1] not in forbidden['excluded_source_components'],i
    assert not included,included
    return forbidden


def preview(parts,actual):
    combined=np.concatenate(list(actual.values()))
    color=np.concatenate([np.tile(bytes_color(parts[i]),(len(t),1)) for i,t in actual.items()])
    views=(
        ('Mast access, signal gear and small platforms',[.82,.23,.83],[0,34.2,1.5],[15,18.5],25),
        ('Foredeck mooring and anchor-chain routes',[.53,.66,.66],[0,12,91],[15,10],26),
        ('Boat davits and ventilators',[1,.27,.18],[0,15,7.2],[21,9],21),
        ('Landing deck fittings and clear roof work area',[.76,.58,-.72],[0,11,-36.5],[27,13.2],21),
    )
    rendered=[(name,render_view(combined,color,np.array(eye),np.array(center),half,px))
              for name,eye,center,half,px in views]
    columns=(rendered[:2],rendered[2:]);space=8; cap=24
    width=sum(max(im.width for _,im in col) for col in columns)+space
    height=max(sum(im.height+cap+space for _,im in col)-space for col in columns)
    canvas=Image.new('RGB',(width,height),'#18202B');draw=ImageDraw.Draw(canvas)
    x=0
    for column in columns:
        y=0
        for name,im in column:
            draw.text((x+8,y+5),name,fill='#E7E8E8')
            canvas.paste(im,(x,y+cap)); y+=im.height+cap+space
        x+=max(im.width for _,im in column)+space
    canvas.save(D/'Preview.png')


def verify():
    d=json.loads((D/'Build.json').read_text('utf-8'))
    old_tree,old=load(INPUT); new_tree,p=load(MODEL)
    new=set(map(int,d['added']));removed=set(map(int,d['removed']));changed=set(d['changed'])
    digest=sha256(MODEL.read_bytes()).hexdigest()
    assert digest==d['model_sha256'] and len(p)==LIMIT==d['parts']
    assert set(p)-set(old)==new and set(old)-set(p)==removed
    assert {i for i in old.keys()&p.keys() if signature(p[i])!=signature(old[i])}==changed
    assert not [i for i,q in p.items() if q.find('color').get('hex')=='FF0000']
    prior=groups(old_tree.find('ship'));after=groups(new_tree.find('ship'))
    for name,g in prior.items():
        expected=[i for i in ids(g) if i not in removed]+[int(i) for i,a in d['added'].items() if a['group']==name]
        assert ids(after[name])==expected
    assert all(p[i].get('ignorePhysics')=='true' for i in new)
    stocks=np.load(D/'stock.npz');actual=meshes(p,stocks)
    assert len(actual)==len(p)
    v=np.array([native.mesh(a)[0] for a in p.values() if a.get('id')=='701'])
    forwards=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert forwards.min()>0 and normals(v[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    refits=repair(d,old,p)
    deck=Decks([native.mesh(p[i])[0][native.F[8:10]] for i in d['evidence']['deck_surface_ids']])
    open_region=manual_zone(d,actual)
    roof=check_rails(d,p,stocks,deck)
    adequate_footing=[]
    for row in d['details']['feet']:
        lowest=points(actual[row['id']])[:,1].min()
        inset=row['point'][1]-lowest
        assert abs(inset-row['inset'])<.0002
        adequate_footing.append(inset)
    ladders=[]
    for r in d['details']['mast_access']:
        v=points(actual[r['id']])
        error=max(abs(v[:,1].min()-r['lower']),abs(v[:,1].max()-r['upper']))
        assert error<.001
        ladders.append(dict(id=r['id'],endpoint_error_m=float(error)))
    radars={i for i,q in p.items() if q.get('id') in {'278','279','282','306'}}
    assert radars=={i for i,q in old.items() if q.get('id') in {'278','279','282','306'}} and not radars&changed
    preview(p,actual)
    verify=dict(sha256=digest,parts=len(p),actual_701=len(forwards),
                min_701_abcd_forward_m=float(forwards.min()),deck=refits,manual_zone=open_region,
                railings=roof,ladder_endpoints=ladders,footing_count=len(adequate_footing),
                stock_type_counts=dict(Counter(r['code'] for r in d['added'].values())),
                prior_radar_ids=sorted(radars),radar_omitted=d['evidence']['radar_omitted'],game_load='Not checked')
    (D/'Verification.json').write_text(json.dumps(verify,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(verify,ensure_ascii=False))


if __name__=='__main__':
    verify()
