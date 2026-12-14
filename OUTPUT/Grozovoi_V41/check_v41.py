import json
from build_v41 import *
from check_v40 import same_xml
from render_v39 import meshes
from build_v38 import plane, clip
from shapely.geometry import Polygon

HULL=('Hull Midbody','Bow Hull','Stern Hull','Anchor Recesses')


def point_distances(points,triangles):
    low,high=points.min(0),points.max(0)
    t=triangles[np.all((triangles.min(1)<=high+.25)&(triangles.max(1)>=low-.25),axis=1)]
    if not len(t):
        return np.full(len(points),np.inf)
    sides=np.roll(t,-1,axis=1)-t
    cross=np.cross(sides[:,0],sides[:,1])
    lengths=np.linalg.norm(cross,axis=1)
    keep=lengths>1e-10
    t,sides,n=t[keep],sides[keep],cross[keep]/lengths[keep,None]
    if not len(t):
        return np.full(len(points),np.inf)
    delta=points[:,None,None,:]-t
    normals=np.einsum('ptei,ti->pte',np.cross(sides,delta),n)
    within=(normals>=-1e-10).all(axis=-1)
    height=abs(np.einsum('pti,ti->pt',delta[:,:,0],n))
    edge_len=np.sum(sides*sides,axis=-1)
    scalar=np.einsum('ptei,tei->pte',delta,sides)/np.maximum(edge_len,1e-14)
    edge_dist=np.linalg.norm(delta-np.clip(scalar,0,1)[...,None]*sides,axis=-1).min(-1)
    return np.where(within,height,edge_dist).min(-1)


def interfaces(parts,gs):
    deck_ids=[i for i in gs['Deck'] if parts[i].get('id')=='701' and parts[i].find('color').get('hex')=='503435']
    wood=top_faces(B.triangles(parts,deck_ids))
    sides=[i for group in HULL for i in gs[group] if parts[i].get('id') in ('0','701')]
    hull=B.triangles(parts,sides)
    hull=hull[hull[:,:,1].max(1)>2.8]
    return wood,hull


def seam_rows(parts,gs):
    wood,hull=interfaces(parts,gs)
    out={}
    for sign,run in RUNS.items():
        for i in run:
            v,_=N.mesh(parts[i])
            a,b=[cap_end(v,sign,d) for d in (False,True)]
            heel=point_distances(np.linspace(v[a[0]],v[b[0]],101),hull)
            inside=point_distances(np.linspace(v[a[3]],v[b[3]],101),wood)
            out[i]={'side':sign,'span_m':[float(v[:,2].min()),float(v[:,2].max())],
                    'to_side_m':float(heel.max()),'to_deck_m':float(inside.max())}
    return out


def cap_wood_overlap(parts,gs):
    wood,_=interfaces(parts,gs)
    faces=top_faces(B.triangles(parts,[i for v in RUNS.values() for i in v]))
    result=0.
    for a in faces:
        lo,hi=a.min(0),a.max(0)
        pa=Polygon(a[:,[0,2]])
        if pa.area<1e-8:
            continue
        sample=wood[np.all((wood.min(1)<=hi+.001)&(wood.max(1)>=lo-.001),axis=1)]
        for b in sample:
            pb=Polygon(b[:,[0,2]])
            if pb.area<1e-8:
                continue
            c=pa.intersection(pb)
            if c.area<1e-10:
                continue
            d=plane(a)-plane(b)
            xy=np.asarray(c.exterior.coords)[:-1]
            q=clip(clip(xy,d,.001),-d,.001)
            if len(q)>=3:
                result+=Polygon(q).area
    return result


def rail_feet(parts,gs):
    stock=meshes()
    core=gs['Deck']+[i for v in RUNS.values() for i in v]
    core+=[i for i in gs['Deck Edges'] if parts[i].get('id')=='701' and i not in core]
    t=top_faces(B.triangles(parts,core))[:,:,[1,0,2]]
    results={}
    for i in gs['Deck Edges']:
        p=parts[i]
        if not (800<=int(p.get('id'))<=815):
            continue
        v=stock[p.get('id')][0]
        feet=B.world(p,v[np.abs(v[:,1])<1e-5])
        sel=np.all((t.min(1)<=feet[:,[1,0,2]].max(0)+.15)&(t.max(1)>=feet[:,[1,0,2]].min(0)-.15),axis=1)
        if not sel.any():
            results[i]=[len(feet),len(feet),None,None]
            continue
        depths=B.exterior(feet[:,[0,2]],t[sel],1.)-feet[:,1]
        d=depths[np.isfinite(depths)]
        results[i]=[len(feet),int((~np.isfinite(depths)|(depths<-.0005)).sum()),
                    float(d.min()) if len(d) else None,float(d.max()) if len(d) else None]
    return results


def verification(strict=True):
    before,s,old=read(BASE)
    root,ship,p=read(MODEL)
    gs=group_ids(ship)
    assert gs==group_ids(s) and list(p)==list(old)
    assert ship.attrib==dict(s.attrib,description=TITLE)
    build_log=json.loads((D/'Build.json').read_text('utf-8'))
    touched=set(PORT+STARBOARD)|set(build_log['wood_join_pieces'])|{i for r in build_log['rails'] for i in r['ids']}
    for i in old.keys()-touched:
        assert same_xml(old[i],p[i]),i
    for a,b in zip([x for x in ship if x.tag!='part'],[x for x in s if x.tag!='part'],strict=True):
        assert same_xml(a,b),a.tag
    for a,b in zip([x for x in root if x.tag!='ship'],[x for x in before if x.tag!='ship'],strict=True):
        assert same_xml(a,b),a.tag

    counts=0
    for i,part in p.items():
        if part.get('id')=='701':
            v,f=N.mesh(part)
            uv=v[f[:2]]
            normals=np.cross(uv[:,1]-uv[:,0],uv[:,2]-uv[:,0])
            assert v[:4,2].mean()>v[4:,2].mean() and normals[:,2].sum()>0,i
            if i in PORT+STARBOARD:
                assert N.volume(v,f)>1e-7,i
            counts+=1
    ends=[]
    for sign,ids in RUNS.items():
        for i,k in zip(ids,ids[1:]):
            a,_=N.mesh(p[i]); b,_=N.mesh(p[k])
            ends.extend(np.linalg.norm(a[cap_end(a,sign,True)]-b[cap_end(b,sign,False)],axis=1))
    assert max(ends)<.001
    nose_v,nose_f=N.mesh(p[STEM[0]])
    # Compare the transverse contact face with the combined side strips and
    # central deck face. The wood meets the tapered closure at a T-junction.
    nose_t=nose_v[nose_f]
    z=nose_v[:,2].min()
    at_join=nose_t[(abs(nose_t[:,:,2]-z).max(1)<1e-6)]
    junction=[]
    for side,i,k in ((-1,13087,13088),(1,31,13090)):
        v,_=N.mesh(p[i]); u,_=N.mesh(p[k]); a=cap_end(v,side,True)
        v=v[a]
        ext=v[[0,2]]
        junction.extend(point_distances(ext,at_join))
        junction.append(float(np.min(np.linalg.norm(u-v[3],axis=1))))
    assert max(junction)<.001,junction
    original=seam_rows(old,gs)
    repaired=seam_rows(p,gs)
    print('Max',max(x['to_side_m'] for x in original.values()),max(x['to_deck_m'] for x in original.values()),
          max(x['to_side_m'] for x in repaired.values()),max(x['to_deck_m'] for x in repaired.values()),flush=True)
    failures=[(i,v) for i,v in repaired.items() if max(v['to_side_m'],v['to_deck_m'])>.001]
    print('Contact failures',failures,flush=True)
    pre=rail_feet(old,gs); post=rail_feet(p,gs)
    rail_failures=[(i,pre[i],v) for i,v in post.items() if v[1]>0]
    print('rail failures',rail_failures,flush=True)
    prev_overlap=cap_wood_overlap(old,gs)
    overlap=cap_wood_overlap(p,gs)
    print('overlaps',prev_overlap,overlap,flush=True)
    if strict:
        assert not failures,failures
        assert not rail_failures,rail_failures
        assert overlap<.00025,overlap
    report={'source_sha256':digest(BASE),'sha256':digest(MODEL),'part_count':len(p),'verified_701_forward':counts,
            'paired_vertex_checks':len(ends),'paired_vertex_max_m':float(max(ends)),'stem_contact_max_m':float(max(junction)),
            'cap_before':original,'cap_after':repaired,'contact_violations':failures,
            'rail_foot_checks':sum(x[0] for x in post.values()),'rail_after':post,'rail_seating_violations':rail_failures,
            'near_coplanar_overlap_before_m2':prev_overlap,'near_coplanar_overlap_after_m2':overlap,'game_load_checked':False}
    write_json(D/'Verification.json',report)


if __name__=='__main__':verification('--diagnose' not in __import__('sys').argv)
