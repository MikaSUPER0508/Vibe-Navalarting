from collections import Counter
import json
import numpy as np
from assembly import HERE, BASE, M, ng, ROOT, read_parts, support_groups, PARAM,PARAM_IN, OUT_TUCK,IN_TUCK,SHOULDER,LEVELS,SHELF

def bounds_clip(mesh,low,high):
    return (mesh.min(1)<=high).all(1)&(mesh.max(1)>=low).all(1)

def span_check(A,B):
    a,f=A;b,g=B
    distance=np.linalg.norm(a[:,None,:]-b[None,:,:],axis=2)
    left=np.argsort(distance.min(1))[:4]
    right=np.argmin(distance[left],axis=1)
    assert len(set(right))==4
    gap=distance[left,right].max()
    assert gap<3e-7,(gap,left,right)
    def diagonal(faces,verts):
        s=[set(t) for t in faces if set(t)<=set(verts)]
        assert len(s)==2,(s,verts,faces)
        return s[0]&s[1]
    lp=diagonal(f,left)
    rp=diagonal(g,right)
    alternate={int(right[q]) for q in range(4) if left[q] in lp}!=rp
    depth=0.
    if alternate:
        p=a[left]
        n=np.cross(p[1]-p[0],p[2]-p[0])
        depth=abs((p[3]-p[0])@n)/np.linalg.norm(n)
        assert depth<.0015,depth
    return gap,depth

def stable_mesh(part):
    v,f=ng.mesh(part)
    def node(tag):return np.array([float(part.find(tag).get(q)) for q in 'xyz'],dtype='float32')
    data=part.find('vertexData')
    local=np.array([[float(data.get(k+u)) for u in 'xyz'] for k in ng.PRE],dtype='float32')
    world=local+node('position')
    return float(np.max(np.linalg.norm(v-world,axis=1)))

def contains(reg,point,tol=2e-6):
    normals=np.cross(reg[:,1]-reg[:,0],reg[:,2]-reg[:,0])
    sizes=np.linalg.norm(normals,axis=1)
    return np.all(np.einsum('ij,ij->i',point-reg[:,0],normals)<=tol*sizes)

def first(origin,direction,tri):
    r=ng.ray_hits(origin,direction,tri)
    return min(r,default=np.inf)

def verify(after,specs,pairs,cap,runs,ribs,ends):
    meshes={i:ng.mesh(after[i]) for i in specs}
    tri={i:v[f] for i,(v,f) in meshes.items()}
    all_new=np.concatenate(list(tri.values()),axis=0)
    max_xml=0.; float32=0.; max_convex=0.
    for i,p in specs.items():
        v,f=meshes[i]
        max_xml=max(max_xml,float(np.max(abs(v-p['points']))))
        assert np.unique(v.round(6),axis=0).shape==(8,3)
        assert ng.volume(v,f)>1e-9
        max_convex=max(max_convex,ng.convex_error(v,f))
        assert np.min(np.linalg.norm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]),axis=1))>1e-8
        es=Counter(tuple(sorted((a,b))) for row in f for a,b in zip(row,np.roll(row,-1)))
        assert set(es.values())=={2}
        float32=max(float32,stable_mesh(after[i]))
    assert max_xml<3e-8 and float32<1e-5
    for _,_,_,c,join in ends:pairs.append((c,join))
    seams=[span_check(meshes[a],meshes[b] if b in meshes else ng.mesh(after[b])) for a,b in pairs]
    cap_source,_=support_groups()
    pts=np.unique(cap_source.reshape(-1,3),axis=0)
    devs=[]
    surface_devs=[]
    for j,seq in enumerate(cap):
        all_ids=[v for i in seq for v in meshes[i][0]]
        d=np.linalg.norm(np.asarray(all_ids)[:,None,:]-pts[None,:,:],axis=2).min(1)
        assert max(d)<3e-8,(j,max(d))
        devs.extend(d)
        a,b=PARAM[j:j+2]
        tang=(b-a)/np.linalg.norm(b-a)
        normal=np.array([-tang[1],0,tang[0]])
        for i in seq:
            v,f=meshes[i]
            for u,w in [(0.08,.16),(.25,.58),(.5,.42),(.76,.83),(.92,.56)]:
                y=np.ptp(v[:,1])*w+v[:,1].min()
                q=np.array([(a+(b-a)*u)[0],y,(a+(b-a)*u)[1]])+.16*normal
                old_d=first(q,-normal,cap_source)
                new_d=first(q,-normal,v[f])
                assert np.isfinite(old_d+new_d),(j,i,u,w)
                surface_devs.append(abs(old_d-new_d))
    assert max(surface_devs)<.00125,max(surface_devs)
    fold_ids={i for seq in cap for i in seq}
    wall_ids={i for assembly in runs for i in assembly[1:]}
    floor_tri=np.concatenate([tri[r[0]] for r in runs],axis=0)
    contacts=[]
    for group in ribs:
        v=np.vstack([meshes[i][0] for i in group])
        y=(LEVELS[1]+LEVELS[2])/2
        mid=meshes[group[2]][0]
        tip=(mid[[2,3]].mean(0)+mid[[6,7]].mean(0))*.5
        root=(mid[[0,1]].mean(0)+mid[[4,5]].mean(0))*.5
        n=(tip-root)/np.linalg.norm(tip-root)
        # With OBJ thickness, the rib tip seats 12–16 mm into the middle fold.
        contact=tip-.002*n
        assert contains(tri[group[2]],contact),(group,contact)
        front=[i for i in fold_ids if contains(tri[i],contact)]
        # A few source corner ribs terminate at the miter and are supported
        # on one face of the adjacent fold.
        assert front,(group,tip,root)
        lowest=meshes[group[0]][0][:4].mean(0)
        assert abs(first(lowest+[0,.012,0],[0,-1,0],floor_tri)-.012)<1e-6,(group,lowest)
        root_contact=root+.0008*n
        assert any(contains(tri[i],root_contact) for i in wall_ids),(group,root_contact)
        contacts.append(group)
    assert len(contacts)==34

    region=[]
    for i,p in after.items():
        if p.get('id') not in ('0','701'):continue
        c=np.array([float(p.find('position').get(a)) for a in 'xyz'])
        if max(abs(c[0])-12,abs(c[2]-13)-18,abs(c[1]-16)-7)>0:continue
        q,f=ng.mesh(p)
        if bounds_clip(q[None,:,:],[-5.7,14,6.9],[5.7,18.2,19.15])[0]:
            region.append(q[f])
    region=np.concatenate(region,axis=0)
    open_counts=[]
    for j in range(5):
        opened=0; source_opened=0
        for u in np.linspace(.075,.925,41):
            interp=lambda p:(1-u)*p[j]+u*p[j+1]
            middle=(interp(SHOULDER)+interp(IN_TUCK))/2
            origin=np.array([middle[0],16.719,middle[1]])
            t=region[bounds_clip(region,origin-[.002,1.55,.002],origin+[.002,.002,.002])]
            result=first(origin,[0,-1,0],t)
            if abs(result-(origin[1]-SHELF))<4e-7:opened+=1
            orig=first(origin,[0,-1,0],M[bounds_clip(M,origin-[.002,1.55,.002],origin+[.002,.002,.002])])
            if abs(orig-(origin[1]-SHELF))<4e-7:source_opened+=1
        assert opened>=30,(j,opened,source_opened)
        open_counts.append((opened,source_opened))
    _,_,old,_=read_parts(BASE)
    v20_window_ver=ROOT/'work/petro_v20_windows/verification.json'
    windows=json.loads(v20_window_ver.read_text(encoding='utf-8'))['features']
    probes=0
    for w in windows:
        center=np.asarray(w['center'])
        n=np.asarray(w['normal'])
        width,height=w['dim']
        tang=np.cross([0.,1.,0.],n)
        tang/=np.linalg.norm(tang)
        up=np.cross(n,tang)
        glass=ng.mesh(after[w['glass']])
        glass=glass[0][glass[1]]
        for u,v in [(0,0),(.38,.16),(-.38,.16),(.31,-.27),(-.31,-.27)]:
            origin=center+tang*u*width+up*v*height+n*.105
            b0=first(origin,-n,glass)
            n0=first(origin,-n,all_new)
            assert np.isfinite(b0) and n0>=b0-1e-7,(w.get('reference'),w['glass'],n0,b0)
            probes+=1
    return {'closed_solids':len(specs),'classes':dict(Counter(e['kind'] for e in specs.values())),
            'maximum_serialization_error_m':max_xml,'game_float32_position_bound_m':float32,
            'max_face_corner_warp_m':max_convex,'shared_faces':len(seams),
            'largest_shared_vertex_error_m':max(x[0] for x in seams),
            'largest_shared_alternate_diagonal_warp_m':max(x[1] for x in seams),
            'fold_vertices_against_OBJ':len(devs),'OBJ_surface_samples':len(surface_devs),
            'worst_OBJ_fold_surface_error_m':float(max(surface_devs)),
            'fitted_regular_ribs':len(contacts),'open_bays_41_probes_each_candidate_source':open_counts,
            'new_obscured_window_samples':0,'window_samples':probes}

