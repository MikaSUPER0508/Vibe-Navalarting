
from build_v12 import B, D, INPUT, MODEL, N, OUT, R, STOCK, distance, exterior, local, make_frame, np, read
from validate_v8 import canonical
from collections import Counter
import json
from zipfile import ZipFile, ZIP_DEFLATED

def gap(a,b):
    d=np.linalg.norm(a[:,None]-b[None],axis=2)
    return round(float(max(d.min(axis=0).max(),d.min(axis=1).max())*1000),6)

def ring_edges(mesh):
    verts,faces=mesh
    _,ids=np.unique(np.round(verts,5),axis=0,return_inverse=True)
    tris=ids[faces]
    return Counter(tuple(sorted((a,b))) for tri in tris for a,b in zip(tri,np.roll(tri,1)))


def bore_clearance(mesh, tube, other_meshes):
    v,_=mesh
    front=v[STOCK['v1148'][:,1]>.49].mean(0)
    back=v[STOCK['v1148'][:,1]<-.49].mean(0)
    frame=make_frame(front,front-back)
    radius=.84*tube['radius']
    q=np.linspace(-radius,radius,14)
    uv=np.array(np.meshgrid(q,q)).reshape(2,-1).T
    uv=uv[np.linalg.norm(uv,axis=1)<radius]
    hits=0
    length=tube['length']
    for a,f in other_meshes:
        w=local(a,frame)
        if not np.all((w.min(0)<[radius,radius,.002])&(w.max(0)>[-radius,-radius,-length])):
            continue
        tri=w[f][:,:,[2,0,1]]
        near=(tri[:,:,0].max(1)>=-length) & (tri[:,:,0].min(1)<=.1)
        if near.any():
            hits+=int(np.count_nonzero(exterior(uv,tri[near],1.)>=-length))
    return len(uv),hits

def edge_clearance(meshes, groups, entry):
    rows=np.array(entry['sections'])
    existing=[(i,meshes[i]) for group in ('Deck','Deck Edges','Bow Hull','Anchor Recesses','Stern Hull')
              for i in groups[group] if i in meshes and i not in entry['single_layer_fascia']]
    z=np.linspace(rows[0,0]+.002,rows[-1,0]-.002,251)
    x,b,t=[np.interp(z,rows[:,0],rows[:,k]) for k in (1,2,3)]
    lam=np.array([.01,.05,.15,.30,.50,.70,.85,.95,.99])
    uv=np.c_[(b[:,None]+(t-b)[:,None]*lam).ravel(),np.repeat(z,len(lam))]
    far=np.repeat(x,len(lam))
    delta=[]
    for sign in (-1,1):
        tri=[]
        for _,(v,f) in existing:
            if max(v[:,2])<rows[0,0] or min(v[:,2])>rows[-1,0] or max(sign*v[:,0])<min(x)-.001:
                continue
            tri.extend(v[f])
        delta.extend(exterior(uv,np.array(tri),sign)-far)
    excess=max(0.,float(np.max(delta)*1000))
    return len(delta),round(excess,6)

def verify():
    _, before, _ = read(INPUT)
    ship, after, groups = read(MODEL)
    report=json.loads((D/'first.json').read_text(encoding='utf8'))
    added={int(i):why for i,why in report['added'].items()}
    removed={int(i) for i in report['removed']}
    changed={int(i) for i in report['updated']}
    kept=set(before)-removed-changed
    assert set(after)==(set(before)-removed)|set(added)
    assert all(canonical(before[i])==canonical(after[i]) for i in kept)
    assert R.digest(MODEL)==report['sha']
    memberships=Counter(i for group in groups.values() for i in group)
    assert set(memberships)==set(after) and set(memberships.values())=={1}
    assert all(int(g.get('primary')) in groups[g.get('name')] for g in ship.findall('./partGroups/group'))
    assert not [i for i,p in after.items() if p.find('color').get('hex').upper()=='FFFF00']
    anchors=[i for i,p in before.items() if p.get('id') in ('894','1194')]
    assert len(anchors)==4 and all(canonical(before[i])==canonical(after[i]) for i in anchors)
    meshes={i:R.actual(p) for i,p in after.items() if i in added or p.get('id') in ('0','701')}
    checks=[]
    failures=[]
    for i,(v,f) in meshes.items():
        kind=after[i].get('id')
        if kind not in ('0','701'):continue
        vol=N.volume(v,f)
        if not np.isfinite(v).all() or vol<=1e-9:failures.append((i,'volume',float(vol)))
        if kind!='701':continue
        delta=float(v[:4,2].mean()-v[4:,2].mean())
        front=float(B.normal(v[f[:2]]).sum(0)[2])
        jac=float(B.jacobian_min(v[:4],v[4:]))
        if min(delta,front)<=0 or jac< -1e-8:failures.append((i,'orientation',delta,front,jac))
        checks.append((delta,front,jac))
    assert not failures,failures
    annulus_meshes=[meshes[i] for i,reason in added.items() if reason=='Shared cylinder rim and host plating']
    annulus=np.concatenate([v[f] for v,f in annulus_meshes])
    details=report['details']
    cylinders={}
    shell=[meshes[i] for g in ('Deck','Deck Edges','Bow Hull','Anchor Recesses','Stern Hull') for i in groups[g] if after[i].get('id') in ('0','701')]
    for name,tube in details['cylinders'].items():
        if name=='previous_tunnel_panels':continue
        part=tube['pipe']
        assert after[part].get('id')=='1148'
        mesh=meshes[part]
        assert set(ring_edges(mesh).values())=={2}
        rim=np.array(tube['pipe_perimeter'])
        pts=np.concatenate([rim+(np.roll(rim,-1,axis=0)-rim)*t for t in (0,.25,.5,.75)])
        v,f=mesh
        on_native=distance(pts,v[f])
        lo,hi=pts.min(axis=0),pts.max(axis=0)
        close=annulus[np.all((annulus.max(axis=1)>=lo-.001)&(annulus.min(axis=1)<=hi+.001),axis=1)]
        on_host=distance(pts,close)
        seam=round(float((on_native+on_host).max()*1000),6)
        print(name,part,len(pts),seam,flush=True)
        assert seam<=1.,(name,seam)
        rays, hits=bore_clearance(mesh,tube,shell)
        assert hits==0,(name,hits)
        cylinders[name]={'instance_id':part,'native_id':1148,'outer_diameter_m':2*tube['radius'],
            'length_m':tube['length'],'triangles':len(f),'welded_closed_manifold':True,
            'seam_samples':len(pts),'seam_upper_bound_mm':seam,
            'bore_structure_check_samples':rays,'bore_structure_blockages':hits}
    assert len(cylinders)==5
    strips={}
    for name in ('bow','stern'):
        entry=details['edge_strips'][name]
        ids=entry['single_layer_fascia']
        sections=entry['sections']
        seams=[]
        for j,section in enumerate(sections[1:-1]):
            z=section[0]
            for side in (0,1):
                a,b=(meshes[ids[index+side]][0] for index in (j*2,(j+1)*2))
                a,b=(v[abs(v[:,2]-z)<.00005] for v in (a,b))
                assert len(a)==len(b)==4
                seams.append(gap(a,b))
        print(name,'fascia seams',max(seams),flush=True)
        assert max(seams)<=1.
        assert not(set(entry['source_strip_removed'])&set(after))
        assert len({tuple(sorted(map(tuple,np.round(meshes[i][0],6)))) for i in ids})==len(ids)
        samples,excess=edge_clearance(meshes,groups,entry)
        print(name,'deck and shell projection',excess,'mm',flush=True)
        assert excess<=1.,(name,excess)
        strips[name]={'parts':len(ids),'former_strip_parts_removed':len(entry['source_strip_removed']),
            'junctions':len(seams),'maximum_world_vertex_gap_mm':max(seams),
            'edge_projection_samples':samples,'maximum_outboard_structure_excess_mm':excess}
    output={'version':'Grozovoi V12','source_sha256':R.digest(INPUT),'save_sha256':R.digest(MODEL),
        'v11_parts':len(before),'v12_parts':len(after),'unmodified_parts':len(kept),
        'old_parts_removed':len(removed),'new_parts':len(added),
        'anchors_unchanged':anchors,'colored_inspection_markers_reset':len(changed),
        'world_snap_tolerance_mm':1.0,'checked_701':len(checks),
        'all_701_abcd_faces_point_toward_bow':True,
        'minimum_abcd_forward_centroid_difference_m':min(i[0] for i in checks),
        'cylindrical_openings':cylinders,'deck_edge_strips':strips,
        'in_game_tested':False}
    verification=OUT/'Grozovoi_V12_Verification.json'
    verification.write_text(json.dumps(output,indent=2)+'\n',encoding='utf8')
    package=OUT.parent/'Grozovoi_V12.zip'
    with ZipFile(package,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for path in (MODEL,OUT/'Grozovoi_V12_Comparison.png',verification):
            z.write(path,path.name)
    with ZipFile(package) as z:
        assert z.testzip() is None and z.read(MODEL.name)==MODEL.read_bytes()
    print('701 checked:',len(checks),'package:',package.stat().st_size,flush=True)

if __name__=='__main__':
    verify()


