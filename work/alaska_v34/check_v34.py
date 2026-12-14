from collections import Counter
from hashlib import sha256
import json

from survey_v34 import D, INPUT, Image, ImageDraw, bytes_color, groups, ids, load, meshes, native, np, render_view, xml_xyz
from build_v34 import MODEL, LIMIT, BELOW
from layout import normals


def signature(part):
    return (part.tag, part.attrib, (part.text or '').strip(), [signature(p) for p in part])


def points(tri):
    return np.unique(tri.reshape(-1,3),axis=0)


def world(part,local):
    return (np.asarray(local)*xml_xyz(part.find('scale')))@native.rotation(part.find('rotation')).T + xml_xyz(part.find('position'))


def contact_hull(t, record, mesh):
    v=points(mesh[record['id']]); direction=np.array(record['axis']); center=np.array(record['center'])
    distance=(v-center)@direction
    foot=v[distance<distance.min()+1e-4]
    root=v[distance>distance.max()-1e-4]
    collar=mesh[record['collar']]
    shaft=mesh[record['shaft']]
    shaft_v=points(shaft); base=shaft_v[shaft_v[:,2]<np.median(shaft_v[:,2])].mean(0)
    high=shaft_v[shaft_v[:,2]>np.median(shaft_v[:,2])].mean(0)
    axis=(high-base)/np.linalg.norm(high-base)
    # Strut foot sampled across its end face. The intersection with each collar
    # is closed in the native prefab and supported by the existing shaft mesh.
    samples=np.concatenate([foot,foot.mean(0)[None]])
    exit_from_collar=[]
    for a in samples:
        proj=center+axis*((a-center)@axis)
        d=a-proj
        stop=native.ray_hits(proj,d,collar)
        assert len(stop)
        exit_from_collar.append(float(stop[0]-np.linalg.norm(d)))
    assert min(exit_from_collar)>.005, (record['id'],exit_from_collar)
    shell_inset=[]
    for a in np.concatenate([root,root.mean(0)[None]]):
        s=native.ray_hits(a-.55*direction,direction,t)
        assert len(s)
        shell_inset.append(float(.55-s[0]))
    assert min(shell_inset)>.012, (record['id'],shell_inset)
    return min(exit_from_collar),min(shell_inset)


def hangar_closed(data,ms,old_groups):
    row=data['evidence']['hangar']
    wall=ms[row['wall']]; edges=points(wall)
    lo,hi=edges.min(0),edges.max(0)
    inner=row['half_width']
    assert lo[0]<-inner-.020 and hi[0]>inner+.020
    assert hi[1]>row['upper']+.012 and lo[1]<row['lower']-.012
    deckids=sum((ids(old_groups[name]) for name in ('Flight deck','Main deck','Raised deck')),[])
    deck=np.concatenate([ms[i] for i in deckids])
    gaps=[]
    for x in np.linspace(-inner+.12,inner-.12,13):
        origin=[x,row['lower']+.36,row['rear']+.12]
        hit=native.ray_hits(origin,[0,-1,0],deck)
        assert len(hit)
        gaps.append(float(lo[1]-(origin[1]-hit[0])))
    assert max(gaps)<.001,(max(gaps),gaps)
    return dict(max_deck_gap_m=max(gaps),door=np.ptp(points(ms[row['door']]),axis=0).tolist())


def check_aegis(data,part_mesh,parts):
    docs=[]
    native_prefab=np.load(D/'stock.npz')['306'].reshape(-1,3)
    for row in data['evidence']['aegis']:
        i=row['id']; source=row['source']
        candidate=parts[i]
        face=world(candidate,native_prefab[native_prefab[:,2]>.148])
        back=world(candidate,native_prefab[native_prefab[:,2]<-.50])
        normal=native.rotation(candidate.find('rotation'))[:,2]
        assert normal@row['normal']>.999999
        wall=part_mesh[1486 if source in (78,80) else 1483]
        seat=part_mesh[i+1]
        bearings=np.concatenate([wall,seat])
        # Trace all front points back toward solid as a geometric seating check.
        front_through=[native.ray_hits(p+.004*normal,-normal,bearings) for p in face]
        finite=[float(ray[0]-.004) for ray in front_through if len(ray)]
        assert finite and min(finite)>.015
        back_inside=0
        for p in points(back.reshape(-1,1,3)):
            rays=native.ray_hits(p,normal,bearings)
            if len(rays) and rays[0]<.95:
                back_inside+=1
        assert back_inside>0
        docs.append(dict(id=i,normal=normal.tolist(),minimum_front_clearance_m=min(finite),
                         supported_front_samples=len(finite),back_bearing_samples=back_inside))
    return docs


def check_access(data,parts,ms):
    docs=[]
    for row in data['evidence']['stairs']:
        i=row['id']
        if row['kind']=='fixed':
            v=points(ms[i]); error=max(abs(v[:,1].min()-row['low']),abs(v[:,1].max()-row['top']))
        else:
            error=max(np.linalg.norm(world(parts[i],row[k])-row[p])
                      for (k,p) in [('local_low','low'),('local_top','top')])
        assert error<.0003,(i,error)
        docs.append(dict(id=i,kind=row['kind'],decoded_endpoint_error_m=float(error)))
    return docs


def preview(parts,ms):
    triangles=np.concatenate(list(ms.values()))
    colors=np.concatenate([np.tile(bytes_color(parts[i]),(len(m),1)) for i,m in ms.items()])
    views=[
        ('Main mast / platforms, rigging and radomes',[.82,.22,.83],[0,33.8,1.6],[16,19],24),
        ('Boat davits and deckhouse fittings',[1,.10,-.14],[4,13.1,9.8],[10,6.3],38),
        ('Enclosed hangar and aft arrays',[.46,.21,-1],[0,15.5,-27.9],[17,9.5],26),
        ('Forward arrays and bridge stairways',[.75,.37,.86],[0,20.5,14],[13,9],33),
        ('Propeller shaft V-brackets', [1,-.56,-.24],[0,-3,-85], [11,5.4],42),
    ]
    pictures=[]
    for title,eye,center,half,px in views:
        img=render_view(triangles,colors,eye,center,half,px)
        pictures.append((title,img))
    left,right=pictures[:2],pictures[2:]
    bg='#18202B'; space=8; cap=24
    width=sum(max(p.width for _,p in column) for column in (left,right))+space
    height=max(sum(p.height+cap+space for _,p in column)-space for column in (left,right))
    canvas=Image.new('RGB',(width,height),bg); draw=ImageDraw.Draw(canvas)
    x=0
    for column in (left,right):
        y=0
        for title,img in column:
            draw.text((x+8,y+6),title,fill='#E7E8E8')
            canvas.paste(img,(x,y+cap)); y+=img.height+cap+space
        x+=max(p.width for _,p in column)+space
    canvas.save(D/'Preview.png')


def check():
    doc=json.loads((D/'Build.json').read_text('utf-8'))
    sha=sha256(MODEL.read_bytes()).hexdigest()
    assert sha==doc['model_sha256']
    before,old=load(INPUT); candidate,p=load(MODEL)
    removed={int(i) for i in doc['removed']}; new={int(i):v for i,v in doc['added'].items()}
    assert set(old)-set(p)==removed and set(p)-set(old)==set(new) and len(p)==doc['parts']<=LIMIT
    assert all(signature(p[i])==signature(old[i]) for i in p.keys()&old.keys())
    old_groups=groups(before.find('ship')); current=groups(candidate.find('ship'))
    assert list(old_groups)==list(current)
    for name,g in old_groups.items():
        expected=[i for i in ids(g) if i not in removed]+[i for i,v in new.items() if v['group']==name]
        assert ids(current[name])==expected
    ms=meshes(p,np.load(D/'stock.npz'))
    assert len(ms)==len(p)
    vertex=np.array([native.mesh(value)[0] for value in p.values() if value.get('id')=='701'])
    bow_dist=vertex[:,:4,2].mean(1)-vertex[:,4:,2].mean(1)
    assert bow_dist.min()>0 and normals(vertex[:,native.F[:2]].reshape(-1,3,3))[:,2].min()>0
    hull=np.concatenate([ms[i] for i in ids(current[BELOW]) if p[i].get('id')=='701'])
    shaft_depth=[contact_hull(hull,r,ms) for r in doc['evidence']['shaft_supports']]
    directors=[]
    for r in doc['evidence']['director_platforms']:
        a=points(ms[r['id']]); base=points(ms[r['pedestal']]);
        intersection=min(a[:,1].max(),base[:,1].max())-max(a[:,1].min(),base[:,1].min())
        assert intersection>.05 and p[r['id']].get('id')=='726'
        directors.append(dict(id=r['id'],cap_overlap_m=float(intersection)))
    report=dict(sha256=sha,parts=len(p),edited_old_parts=0,removed=len(removed),added=len(new),
                stock_types=dict(Counter(j['code'] for j in new.values())),
                native_701_min_forward_delta_m=float(bow_dist.min()),hangar=hangar_closed(doc,ms,old_groups),
                arrays=check_aegis(doc,ms,p),stairs=check_access(doc,p,ms),director_platforms=directors,
                shaft_foot_min_inset_m=min(s[0] for s in shaft_depth), shaft_root_min_inset_m=min(s[1] for s in shaft_depth),
                game_load='Not checked')
    preview(p,ms)
    (D/'Verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':
    check()
