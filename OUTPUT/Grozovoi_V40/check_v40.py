from build_v40 import *
from check_v39 import intersections
from render_v39 import meshes
from scipy.spatial import ConvexHull


def shape(part):
    v,_=N.mesh(part)
    return profile(v)


def local_parts(parts,stock):
    result={}
    for i,p in parts.items():
        x,y,z=B.xyz(p,'position')
        if y>=2.8 and -42<z<39 and (p.get('id') in stock or p.get('id') in ('701','0')):
            v,f=B.world_mesh(p,stock)
            result[i]=v[f]
    return result


def surface_index(geo):
    return {i:(t.min((0,1)),t.max((0,1))) for i,t in geo.items()}


def contacts(i,geo,index,candidates):
    lo,hi=index[i]
    for j in candidates:
        if i==j or j not in geo:
            continue
        a,b=index[j]
        if np.all((a<=hi)&(b>=lo)):
            hits=intersections(geo[i],geo[j])
            if len(hits):
                yield j,hits


def section(t,y):
    a,b=t.reshape(-1,3),np.roll(t,-1,axis=1).reshape(-1,3)
    keep=(a[:,1]-y)*(b[:,1]-y)<0
    a,b=a[keep],b[keep]
    if len(a)<3:
        return Polygon()
    pts=a+(b-a)*((y-a[:,1])/(b[:,1]-a[:,1]))[:,None]
    return B.sh.MultiPoint(pts[:,[0,2]]).convex_hull


def same_xml(a,b):
    if a.tag!=b.tag or a.attrib!=b.attrib or (a.text or '').strip()!=(b.text or '').strip() or len(a)!=len(b):
        return False
    return all(same_xml(x,y) for x,y in zip(a,b))


def verify():
    report=json.loads((D/'Build.json').read_text('utf-8'))
    original,oldship,old=read(BASE)
    root,ship,p=read(MODEL)
    sha=digest(MODEL)
    assert sha==report['sha256'] and digest(BASE)==report['source_sha256']==digest(SOURCE)
    added,edited,removed=([{int(i):v for i,v in report[k].items()} for k in ('added','changed','removed')])
    assert set(p)-set(old)==set(added) and set(old)-set(p)==set(removed)
    assert all(same_xml(p[i],old[i]) for i in (old.keys() & p.keys())-edited.keys())
    assert ship.attrib==dict(oldship.attrib,description=TITLE)
    assert all(same_xml(a,b) for a,b in zip([x for x in root if x.tag!='ship'],[x for x in original if x.tag!='ship'],strict=True))
    assert all(same_xml(a,b) for a,b in zip([x for x in ship if x.tag not in ('part','partGroups')],
                                        [x for x in oldship if x.tag not in ('part','partGroups')],strict=True))
    for g,ids in group_ids(oldship).items():
        assert [i for i in ids if i not in removed]==[i for i in group_ids(ship)[g] if i not in added]
    forward=0
    for i,part in p.items():
        if part.get('id')!='701':
            continue
        v,f=N.mesh(part)
        fronts=v[f[:2]]
        cross=np.cross(fronts[:,1]-fronts[:,0],fronts[:,2]-fronts[:,0])
        assert v[:4,2].mean()>v[4:,2].mean() and cross[:,2].sum()>0,i
        if i in added or i in edited:
            assert N.volume(v,f)>1e-10
        forward+=1
    all_changes=added | edited
    decks=[]
    for item in report['deck_openings']:
        label=item['source']+' through opening'
        initial=[i for i,name in (edited|removed).items() if name==label]
        final=item['ids']
        cut=rectangle(*item['xz_bounds'])
        levels=defaultdict(lambda:([],[]))
        for direction,parts,ids in ((0,old,initial),(1,p,final)):
            for i in ids:
                v,_=N.mesh(parts[i]); levels[(round(v[:,1].min(),6),round(v[:,1].max(),6))][direction].append(profile(v))
        errors=[]
        for (a,b),(orig,new) in levels.items():
            assert a>=item['y_min']-.0004 and b<=item['y_max']+.0004
            kept=union_all(orig).difference(cut)
            actual=union_all(new)
            difference=actual.symmetric_difference(kept).area
            overlap=sum(p.area for p in new)-actual.area
            intrusion=actual.intersection(cut.buffer(-.00001)).area
            # Compare the saved section and expected hole boundary. Ignore only zero-area polygon fragments.
            err=max(difference,overlap,intrusion)
            assert err<.000025,(label,err)
            errors.append(err)
        decks.append({'source':item['source'],'y_m':item['y_max'],'layers':len(levels),
                      'opening_xz_m':item['xz_bounds'],'max_deck_area_error_m2':max(errors)})
    stock=meshes(); geo=local_parts(p,stock); index=surface_index(geo)
    route_ids={run['id'] for run in report['ladder_segments']}
    surfaces=[i for i in geo if p[i].get('id') not in ('28','792','793','795','796','857','858','859','860','929')]
    treads=[]
    for run in report['ladder_segments']:
        i=run['id']; part=p[i]
        for j,q in contacts(i,geo,index,surfaces):
            local=((q-B.xyz(part,'position'))@N.rotation(part.find('rotation')))/B.xyz(part,'scale')
            keep=(local[:,2]>(.064 if run['code']==28 else .183)) & (q[:,1]>run['a'][1]+.045) & (q[:,1]<run['b'][1]+.016)
            label=all_changes.get(j,'')
            if 'bracket' in label or 'stand-off' in label:
                keep &= np.abs(local[:,0])<.153
            if np.any(keep):
                treads.append((i,j,q[keep].mean(0).round(3).tolist()))
    assert not treads,treads
    for item in decks:
        x0,z0,x1,z1=item['opening_xz_m']
        y=item['y_m']-.007
        lo,hi=np.array([x0,y,z0]),np.array([x1,y,z1])
        lane=rectangle(x0+.065,z0+.025,x1-.065,z1-.025)
        cover=[]
        for i in surfaces:
            a,b=index[i]
            if p[i].get('id') in ('701','0') and np.all((a<hi)&(b>lo)):
                poly=section(geo[i],y)
                intrusion=poly.intersection(lane).area
                if intrusion>1e-6:
                    cover.append((i,intrusion))
        assert sum(m for _,m in cover)<.006,(item['source'],cover)
        item['solid_area_in_upper_lane_m2']=sum(a for _,a in cover)
    seat={}
    for spec in report['aerials']['whips']:
        ids=spec['ids']
        bearing=[]
        for i in ids[:2]:
            hit=[j for j,q in contacts(i,geo,index,old.keys()) if p[j].get('id') in ('0','701')]
            assert hit,(spec['source'],i)
            bearing.append(hit)
        seat[spec['source']]=bearing
    wire={}
    for line in report['aerials']['wire_runs']:
        i=line['id']
        endpoint=[]
        for loc in ('a','b'):
            end=np.asarray(line[loc])
            joined=[]
            for j in surfaces:
                if i==j or p[j].get('id') not in ('701','0'):
                    continue
                lo,hi=index[j]
                if np.any(end<lo-.016) or np.any(end>hi+.016):
                    continue
                v=np.unique(geo[j].reshape(-1,3),axis=0)
                q=ConvexHull(v).equations
                if np.max(q[:,:3]@end+q[:,3])<.016:
                    joined.append(j)
            assert joined,(line['source'],loc,line[loc])
            endpoint.append(joined)
        wire[line['source']]=endpoint
    record={'sha256':sha,'source_sha256':digest(BASE),'part_count':len(p),'verified_701_forward':forward,
            'deck_openings':decks,'ladder_segments_checked':len(route_ids),'tread_obstructions':treads,
            'whip_anchors':seat,'wire_end_connections':wire,'game_load_checked':False}
    write_json(D/'Verification.json',record)
    print(json.dumps(record,ensure_ascii=False),flush=True)


if __name__=='__main__':
    verify()
