from hashlib import sha256
import json

from model import D, INPUT, MODEL, STOCK, Ship, groups, ids, load, meshes, native, normals, np, points, signature, world, xml_xyz
from rails import flat_surfaces
from bow import outer_face, skin
from trim import mass_table
from hydro_v37 import as_report, rows
from power import estimate
from survey_v38 import Image, ImageDraw, bytes_color, render_view


def bow_check(b,doc,parts,actual,stock):
    surface=skin(b);records=[]
    for r in doc['details']['numbers']:
        i=r['id'];p=parts[i];v=points(actual[i]);f=native.rotation(p.find('rotation'))
        assert p.get('ignorePhysics')=='true' and r['code']==int(p.get('id'))
        n=np.array(r['normal']);assert n@-f[:,2]>.99999 and r['side']*n[0]>.8
        if r['code']==1161:
            base=v[v@f[:,1]<np.quantile(v@f[:,1],.14)]
            assert (base@-f[:,0]).mean()>(v@-f[:,0]).mean()
        hit=np.array([outer_face(surface,r['side'],q[1],q[2]) for q in v]);offset=(v-hit)@n
        assert offset.max()<.19 and (offset>=-.012).mean()>.90,(i,offset.min(),offset.max())
        records.append(dict(id=i,range_m=[float(offset.min()),float(offset.max())]))
    for side in (-1,1):
        face=[r for r in doc['details']['numbers'] if r['side']==side and r['layer']=='face']
        assert [r['code'] for r in face]==[1161,1159]
        a,c=[xml_xyz(parts[r['id']].find('position')) for r in face]
        assert (c-a)@-native.rotation(parts[face[0]['id']].find('rotation'))[:,0]>1.8
    anchors=[]
    for r in doc['details']['anchors']:
        i=r['id'];p=parts[i];assert p.get('id')=='1549'
        v=points(actual[i]);n=np.array(r['outward']);center=np.array(r['face'])
        hit=np.array([outer_face(surface,r['side'],q[1],q[2]) for q in v]);delta=(v-hit)@n
        assert delta.max()>.26 and delta.min()<-.03 and (delta>0).mean()>.55,(i,delta.min(),delta.max())
        anchors.append(dict(id=i,exposed_points=float((delta>0).mean()),outward_clearance_m=float(delta.max())))
    return records,anchors


def rail_check(b,doc,p,stock):
    floors={x['label']:flat_surfaces(b,x['deck_ids'])[1] for x in doc['details']['platforms']}
    worst=0.
    for row in doc['details']['railings']:
        q=p[row['id']];mesh=points(stock[q.get('id')]);low=mesh[mesh[:,1]<.002]
        coord=world(q,low);y=floors[row['layer']].y(coord[:,0],coord[:,2]);delta=y-coord[:,1]
        assert np.isfinite(delta).all() and min(delta)>-.002 and max(delta)<.09,(row['id'],row['layer'],delta.min(),delta.max())
        worst=max(worst,float(delta.max()))
    return dict(parts=len(doc['details']['railings']),max_column_embed_m=worst,layers=len(floors))


def blocks_check(doc,p,actual):
    # Probe the actual even keel sections rather than bounds of the decorative props.
    shell=np.concatenate([actual[i] for i in range(2,1400) if i in actual and p[i].get('id')=='701'
                          and actual[i][...,1].min()<-1])
    ans=[]
    for row in doc['details']['buoyancy_blocks']:
        i=row['id'];verts=points(actual[i]);lo,hi=verts.min(0),verts.max(0);clearance=[]
        for y in np.linspace(lo[1],hi[1],4):
            for z in np.linspace(lo[2],hi[2],8):
                for s,x in ((-1,lo[0]),(1,hi[0])):
                    face=outer_face(shell,s,y,z)
                    clearance.append(float(s*(face[0]-x)))
        assert min(clearance)>.05,(i,min(clearance))
        ans.append(dict(id=i,min_side_clearance_m=min(clearance)))
    return ans


def render(p,mesh):
    t=np.concatenate(list(mesh.values()));c=np.concatenate([np.tile(bytes_color(p[i]),(len(q),1)) for i,q in mesh.items()])
    views=[('Starboard bow',[1,.17,.38],[5,8.3,94],[14,6.8],38),('Port bow',[-1,.17,.38],[-5,8.3,94],[14,6.8],38),
           ('Upper decks',[.83,.59,.31],[0,17.1,-9],[38,14],18),('Mast platforms',[.84,.35,.79],[0,31.2,1],[11.8,11],24)]
    panels=[(name,render_view(t,c,np.array(eye),np.array(center),box,px)) for name,eye,center,box,px in views]
    height=max(panels[0][1].height,panels[1][1].height)+max(panels[2][1].height,panels[3][1].height)+54
    width=max(panels[0][1].width+panels[1][1].width,panels[2][1].width+panels[3][1].width)+8
    out=Image.new('RGB',(width,height),'#18202B');draw=ImageDraw.Draw(out)
    y=0
    for row in (panels[:2],panels[2:]):
        x=0
        for title,im in row:
            draw.text((x+8,y+6),title,fill='white');out.paste(im,(x,y+25));x+=im.width+8
        y+=max(im.height for _,im in row)+27
    out.save(D/'Preview.png')


def check():
    doc=json.loads((D/'Build.json').read_text('utf-8'));b=Ship()
    t,p=load(MODEL);checksum=sha256(MODEL.read_bytes()).hexdigest()
    assert checksum==doc['model_sha256'] and len(p)==doc['parts']<=3500
    assert p.keys()-b.old.keys()==set(map(int,doc['added'])) and b.old.keys()<=p.keys()
    assert {i for i in b.old if signature(b.old[i])!=signature(p[i])}==set(map(int,doc['changed']))
    g=groups(t.find('ship'))
    for name,group in b.groups.items():
        assert ids(g[name])==ids(group)+[int(i) for i,r in doc['added'].items() if r['group']==name]
    v=np.array([native.mesh(q)[0] for q in p.values() if q.get('id')=='701'])
    fwd=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    assert fwd.min()>0 and normals(v[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    for i,q in p.items():
        if q.get('id')=='701':assert np.array_equal(native.mesh(q)[0],native.mesh(b.old[i])[0])
    s=np.load(STOCK);m=meshes(p,s)
    nums,anchors=bow_check(b,doc,p,m,s);rails=rail_check(b,doc,p,s);blocks=blocks_check(doc,p,m)
    vents=[i for i,q in p.items() if q.get('id')=='54'];assert vents==doc['details']['vents']
    assert all(p[i].find('color').get('hex')=='74787A' for i in vents)
    hydro=as_report(rows(p,mass_table(p),[]));assert hydro==doc['evidence']['hydro']['after']
    power=estimate(p,g,m,hydro)
    info=dict(sha256=checksum,parts=len(p),rails=rails,numbers=nums,anchors=anchors,buoyancy_blocks=blocks,vents=len(vents),
              hull_701_count=len(v),hydro=hydro,propulsion=power,offline_preview_missing_ids=sorted(p.keys()-m.keys()),game_load='Not checked')
    render(p,m)
    (D/'Verification.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(info,ensure_ascii=False))


if __name__=='__main__':
    check()
