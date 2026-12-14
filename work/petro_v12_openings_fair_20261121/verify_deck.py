from common import *
from shapely import contains_xy, covers, points
from shapely.ops import polygonize
from check_curves import hits_along
from cut_openings import BLOCKERS, surveyed_openings


LOWEST_CLEAR = {
    6.3255: 4.076,
    10.8255: 8.579,
    16.4625: 16.065,
    22.0755: 19.780,
    28.8255: 28.430,
    33.1395: 30.755,
}


def unchanged_scope(old, new, report):
    original, before=old; result, after=new
    added=set(after)-set(before)
    changed={i for i in before if i in after and canon(before[i])!=canon(after[i])}
    assert set(before)<=set(after)
    inherit={i:int(owner) for owner,change in report['opening_panels'].items() for i in change['additional_ids']}
    assert added==set(inherit)
    assert changed==set(report['edited_parts']) and len(after)==report['resulting_parts']
    assert len(groups(original))==len(groups(result))
    for (g,a),(h,b) in zip(groups(original),groups(result)):
        assert {k:v for k,v in g.attrib.items() if k!='ids'} == {k:v for k,v in h.attrib.items() if k!='ids'}
        assert b==a | {i for i,source in inherit.items() if source in a}
        assert b<=set(after)
    assert original.attrib==result.attrib and original.find('ship').attrib==result.find('ship').attrib
    anchor=PRIOR_BUILD['anchor']['new_1669']
    v0=copy.deepcopy(before[anchor]);v1=copy.deepcopy(after[anchor])
    payloads=[json.loads(e.findtext('advancedHullDesign/payload')) for e in (v0,v1)]
    for e in (v0,v1):
        e.find('advancedHullDesign/payload').text=''
    assert canon(v0)==canon(v1)
    for payload in payloads:
        for ring in payload['shape']['rings']:
            for p in ring['points']:
                p['modelPosition'].pop('x')
    assert payloads[0]==payloads[1]
    hardware=[p for p in before if before[p].get('id') in ('894','1194','228')]
    assert not set(hardware)&changed
    for i in added | {q for q in changed if q!=anchor}:
        e=after[i]
        v,f=ng.mesh(e);outline=flat_top(e,v[:,1].max())
        ring=np.round(np.asarray(outline.exterior.coords)[:-1],6)
        axis,counts=np.unique(ring[:,1],return_counts=True)
        assert len(axis)==2 and np.all(counts==2), (i,ring)
        assert e.get('id')=='701' and ng.volume(v,f)>1e-9
        source=before[inherit.get(i,i)]
        assert canon(e.find('color'))==canon(source.find('color')) and canon(e.find('armor'))==canon(source.find('armor'))
    return dict(before=len(before),after=len(after),added=len(added),changed=sorted(changed),
                unchanged=len(before)-len(changed),unchanged_anchor_and_chain_parts=len(hardware))


def collect_meshes(parts):
    meshes={}
    prefabs={k[1:]:(DEPOT[k],DEPOT['f'+k[1:]]) for k in DEPOT.files if k.startswith('v')}
    for i,e in parts.items():
        t=e.get('id')
        if t in ['0','701']:
            v,f=ng.mesh(e)
        elif t in prefabs:
            q,f=prefabs[t]
            v=vec(e,'position')+(q*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
        else:
            continue
        if v[:,1].max()>=4.0:
            meshes[i]=(v,f,v.min(0),v.max(0))
    return meshes


def surrounding_surfaces(meshes, y, bounds, depth):
    width=np.r_[np.array(bounds[:2])-.45,np.array(bounds[2:])+.45]
    for i,(v,f,lo,hi) in meshes.items():
        if (hi[1]<depth-1e-5 or lo[1]>y+.05 or
            np.any(hi[[0,2]]<width[:2]) or np.any(lo[[0,2]]>width[2:])):
            continue
        yield i,v[f]


def cross_section(triangles, y):
    edges=[]
    for tri in triangles[(triangles[:,:,1].min(1)<y)&(triangles[:,:,1].max(1)>y)]:
        xz=[]
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            if (a[1]<y)!=(b[1]<y):
                hit=a+(b-a)*(y-a[1])/(b[1]-a[1])
                xz.append(hit[[0,2]])
        if len(xz)==2 and np.linalg.norm(np.subtract(*xz))>2e-7:
            edges.append(LineString(np.round(xz,7)))
    loops=list(polygonize(union_all(edges,grid_size=1e-7)))
    return union_all(loops,grid_size=1e-7)


def verify_opening(parts, meshes, y, p, evidence):
    low=LOWEST_CLEAR[y]
    x0,z0,x1,z1=p.bounds
    line=np.stack(np.meshgrid(np.linspace(x0,x1,47),np.linspace(z0,z1,47)),axis=-1).reshape(-1,2)
    interior=p.buffer(-.003)
    pts=line[contains_xy(interior,line[:,0],line[:,1])]
    blockers={}
    top_faces=[]
    for i,t in surrounding_surfaces(meshes,y,p.bounds,low):
        hits=np.zeros(len(pts),dtype=bool)
        for ix, heights in hits_along(pts,t,[0,2],1):
            hits[ix] |= (heights>low) & (heights<=y+.0003)
        # A vertical ray can stay inside a solid throughout the tested
        # depth without crossing a face. Include the solid at mid-depth.
        section=cross_section(t,.5*(low+y))
        if not section.is_empty:
            hits |= contains_xy(section,pts[:,0],pts[:,1])
        if np.any(hits):blockers[i]=int(hits.sum())
        for tri in t[np.max(abs(t[:,:,1]-y),axis=1)<.00012]:
            pl=Polygon(tri[:,[0,2]])
            if pl.area>1e-9:
                top_faces.append(pl)
    top=union_all(top_faces,grid_size=GRID)
    rails=[]
    for i in evidence['bordering_live_rails']:
        e=parts[i];v=DEPOT['v'+e.get('id')];feet=v[v[:,1]<.0013]
        foot=vec(e,'position')+(feet*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
        support=top.buffer(.002)
        # Single-part rails group into their actual post-bottom vertices.
        n=int((~covers(support,points(foot[:,[0,2]]))).sum())
        assert n==0, (y,i,n)
        rails.append(i)
    top_cover=top.intersection(p).area
    assert top_cover < .00011, (y,top_cover)
    expected=({15012} if y==28.8255 else set())
    assert set(blockers)==expected, (y,blockers)
    unobstructed=len(pts)-sum(blockers.values())
    assert unobstructed>=.30*len(pts)
    return dict(y=y,bounds=list(p.bounds),area_m2=float(p.area),deck_surface_inside_m2=float(top_cover),
                tested_depth_m=y-low,samples=len(pts),open_samples=unobstructed,existing_occupancy=blockers,
                supported_original_rails=rails)


def main():
    root0,old=load(SOURCE)
    candidate=D/'candidate.na'
    root1,new=load(candidate)
    report=json.loads((D/'build.json').read_text('utf8'))
    assert sha(candidate)==report['candidate_sha256'] and sha(LIVE)==report['source_sha256']
    results=unchanged_scope((root0,old),(root1,new),report)
    meshes=collect_meshes(new)
    apertures=[verify_opening(new,meshes,*q) for q in surveyed_openings()]
    write_json(D/'verified_deck.json',dict(candidate_sha256=sha(candidate), scope=results,apertures=apertures,
                                          in_game_tested=False))
    print(results)
    for row in apertures:
        print(row)


if __name__=='__main__':
    main()
