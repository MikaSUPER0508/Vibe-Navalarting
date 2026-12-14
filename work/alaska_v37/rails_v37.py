import json

from survey_v37 import V36, ids, np, world, xml_xyz
from edges_v36 import rail_endpoints, reduce_path, stock_rail, surfaces, MODERN
from build_v35 import DECK
from layout import unit


def uncovered(intervals,lo,hi):
    start=lo; result=[]
    for a,c in sorted(intervals):
        if c<lo or a>hi:
            continue
        if a-start>.055:
            result.append((start,min(a,hi)))
        start=max(start,c)
    if hi-start>.055:
        result.append((start,hi))
    return result


def boundary(scene,z):
    mask=(abs(scene.delta[:,2])>1e-8)&(z>=np.minimum(scene.a[:,2],scene.c[:,2])-1e-6)&(z<=np.maximum(scene.a[:,2],scene.c[:,2])+1e-6)
    v=scene.a[mask]+(z-scene.a[mask,2])[:,None]/scene.delta[mask,2,None]*scene.delta[mask]
    return float(v[:,0].max())


def chosen_code(length):
    return 1285 if length<1.45 else 1286 if length<2.6 else 1287 if length<3.9 else 1288 if length<5.6 else 1290


def add_path(b,path,height,label):
    for a,c in zip(path,path[1:]):
        l=np.linalg.norm(c-a)
        if l<.035:
            continue
        key=stock_rail(b,chosen_code(l),a,c,height,DECK,[5,label])
        b.details['rails'].append(dict(id=key,variant=label,ends=[a.tolist(),c.tolist()]))


def rail_completion(b):
    b.edges,deck_ids=surfaces(b)
    b.evidence['edge_deck_ids']=deck_ids
    scene=b.edges['deck'];b.deck=scene.field
    old=json.loads((V36/'Build.json').read_text('utf-8'))
    target=float(old['evidence']['rail_clearance']['inset_m'])
    existing={-1:[],1:[]};stern={}
    data=[r for r in old['details']['rails'] if r['id'] in b.old]
    for r in data:
        if r['deck']!='deck':
            continue
        p=b.old[r['id']];q=rail_endpoints(p,b);side=int(np.sign(q[:,0].mean()))
        if r.get('stern_return'):
            if side not in stern or q[:,2].min()<stern[side][2]:
                stern[side]=q[np.argmin(q[:,2])]
            continue
        q=q[np.argsort(q[:,2])]
        existing[side].append(q)

    for side in (-1,1):
        qs=np.concatenate(existing[side]); intervals=[(pair[0,2],pair[1,2]) for pair in existing[side]]
        for lo,hi,high in [(-105.28,-60.30,.94),(-7.80,18.20,.94),(18.62,65.135,.95)]:
            for a,c in uncovered(intervals,lo,hi):
                samples=[]
                for z in np.linspace(a,c,max(3,int(np.ceil((c-a)/.30))+1)):
                    x=side*(boundary(scene,z)-target)
                    y=float(scene.field.y(x,z));assert np.isfinite(y)
                    near=qs[np.argmin(abs(qs[:,2]-z))]
                    q=near if abs(near[2]-z)<.002 and abs(near[1]-y)<.06 else np.array([x,y-.028,z])
                    samples.append(q)
                path=reduce_path(np.array(samples))
                add_path(b,path,high,'continuous mooring-side edge')
    # Join quarters along the actual transom curve, staying on the shell at
    # the center where the last rockered deck sections meet.
    a,c=stern[-1],stern[1]
    path=[a]
    arr=scene.a
    for x in (-4.55,-1.86,0,1.86,4.55):
        q=scene.delta[:,0]
        mask=(abs(q)>1e-8)&(x>=np.minimum(arr[:,0],scene.c[:,0])-1e-6)&(x<=np.maximum(arr[:,0],scene.c[:,0])+1e-6)
        old=arr[mask]+(x-arr[mask,0])[:,None]/q[mask,None]*scene.delta[mask]
        z=old[:,2].min()+target
        path.append(np.array([x,float(scene.field.y(x,z))-.028,z]))
    path.append(c)
    add_path(b,path,.925,'stern closed outer edge')
    b.evidence['rails']=dict(target_edge_inset_m=target,continuity_through_mooring=True,existing_reference_ids=[154,155,462],
                             prior_flight_net_ids=ids(b.groups['Flight deck'])[7:])


def incline_net(b):
    baseline=json.loads((V36/'Build.json').read_text('utf-8'))['details']['net']
    slope=np.radians(10.);up=np.array([0.,1.,0.]);out=[]
    center=(b.lo[345]+b.hi[345])*.5
    anchor=center.copy();anchor[0]=b.lo[345][0]
    for row in baseline:
        i=row['id'];p=b.old[i]
        assert p.get('id')=='345'
        away=np.array(row['out']);away=unit(away-up*(away@up));along=np.cross(away,up)
        across=np.cos(slope)*away-np.sin(slope)*up
        frame=np.column_stack((across,np.cross(along,across),along))
        scale=xml_xyz(p.find('scale'));seat=world(p,anchor)
        loc=seat-frame@(anchor*scale)
        b.transform(i,loc,frame,scale,'Incline the original flight deck safety net ten degrees inward')
        out.append(dict(id=i,kind=row['kind'],out=away.tolist(),hinge_local=anchor.tolist(),hinge_world=seat.tolist()))
    b.details['flight_net']=out
