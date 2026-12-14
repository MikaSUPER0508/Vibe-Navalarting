from base import *
from rail_edit import basic_rail
from waves import WING_REAR, project_height
from study import T, MAT, split_components
from scipy.spatial.distance import cdist
from shapely.ops import nearest_points
from check_and_snap import write_world
from shapely.geometry import MultiPoint

def deck_skin():
    gids=set().union(*(items for group,items in groups(root) if group.get('hotkey') in ('1','7','0')))
    triangles=[]
    for i in gids:
        if i not in by or by[i].get('id')!='701':continue
        v,f=ng.mesh(by[i])
        if v[:,1].max()<3.8:continue
        t=v[f];n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        triangles.extend(t[abs(n[:,1])>.7*np.linalg.norm(n,axis=1)])
    return np.array(triangles)

def waves(edit,deck):
    old_out={110:104,508:72,504:498,505:507,527:520,542:528}
    braces=[];restored=[]
    for wing,outer in old_out.items():
        template=edit.by[outer];oldshape=ng.mesh(pre[outer])[0]
        previous=ng.mesh(load(P/'candidate.na')[1][outer])[0]
        curr=ng.mesh(template)[0]
        assert np.max(abs(curr-previous))<.001,(wing,outer)
        # Restore all transform and shape fields from the pre-edit user's part.
        for tag in ('vertexData','position','rotation','scale'):
            template.find(tag).attrib=dict(pre[outer].find(tag).attrib)
        assert np.array_equal(ng.mesh(template)[0],oldshape)
        restored.append(outer)
        v,_=ng.mesh(edit.by[wing]);corn=v[WING_REAR[wing]]
        hi=corn[np.argsort(corn[:,1])[-2:]];hi=hi[np.argsort(abs(hi[:,0]))]
        lo=corn[np.argsort(corn[:,1])[:2]];lo=lo[np.argsort(abs(lo[:,0]))]
        t=hi[1,[0,2]]-hi[0,[0,2]];t/=np.linalg.norm(t)
        n=np.array([t[1],-t[0]])
        if n[1]>0:n=-n
        fractions=[.18,.35] if wing in (504,505) else [.23,.48,.73]
        for frac in fractions:
            top=hi[0]+frac*(hi[1]-hi[0]);base=lo[0]+frac*(lo[1]-lo[0])
            reach=.64 if wing in (110,508) else .78
            side=[]
            for offset in [-.06,.06]:
                foot=base[[0,2]]+offset*t-.016*n
                head=top[[0,2]]+offset*t-.028*n
                toe=foot+reach*n
                band=deck[(deck[:,:,2].min(1)<max(foot[1],toe[1])+.1)&(deck[:,:,2].max(1)>min(foot[1],toe[1])-.1)]
                y0=project_height(foot,band);yt=project_height(toe,band)
                assert y0 is not None and yt is not None
                side.append([[foot[0],y0-.008,foot[1]],[toe[0],yt-.008,toe[1]],[toe[0],yt+.023,toe[1]],[head[0],top[1]-.045,head[1]]])
            e=solid_between(np.array(side[0]),np.array(side[1]),template)
            ident=edit.append(e,'interior_wave_brace',edit.memberships([wing,outer]))
            braces.append(dict(id=ident,wing=wing,station_fraction=frac,normal=n.tolist(),tangent=t.tolist(),angle=float(np.degrees(np.arccos(np.clip(abs(n@t),0,1))))))
    return dict(restored_outer=restored,interior=braces)

def external(edit,deck):
    # Resolve against the current real rods to retain deliberately broken runs.
    rows={r['instanceId']:r for r in guide if r['instanceId'] in by and by[r['instanceId']].get('id')=='0'}
    result=[];removed=set()
    for i,row in rows.items():
        if row.get('rail_height')!=1.075:continue
        ids=[i-4,i-2,i]
        assert all(j in rows and rows[j]['kind']=='railing_bar' and rows[j]['side']==row['side'] for j in ids)
        v,_=ng.mesh(by[i]);points=np.array([v[:24].mean(0),v[24:].mean(0)])
        band=deck[(deck[:,:,2].min(1)<points[:,2].max()+.1)&(deck[:,:,2].max(1)>points[:,2].min()-.1)]
        for p in points:
            h=project_height(p[[0,2]],band);assert h is not None and abs(h+1.075-p[1])<.175,(i,h,p)
            p[1]=h-.012
        e=basic_rail(*points,1.092,color(by[i]))
        ident=edit.append(e,'outer_native_rail',edit.memberships(ids))
        result.append(dict(id=ident,old=ids,a=points[0].tolist(),b=points[1].tolist()))
        removed.update(ids)
    posts={i for i,r in rows.items() if r['kind']=='railing_post'}
    # Native rail families include stanchions. Each old post must stand next to
    # a surviving native path or one of the just-converted paths.
    from rail_edit import nominal_line
    lines=[nominal_line(e) for e in edit.by.values() if 800<=int(e.get('id'))<=815 and vec(e,'position')[1]<7.6]
    near=union_all(lines)
    offsets={i:Point(vec(by[i],'position')[[0,2]]).distance(near) for i in posts}
    assert max(offsets.values())<.14,(max(offsets,key=offsets.get),max(offsets.values()))
    edit.remove(removed|posts,'outer_old_rail_rods')
    return dict(runs=result,removed_posts=sorted(posts),removed_members=len(removed|posts),max_post_axis_offset=max(offsets.values()))

def frames(edit):
    records=[]
    for zmid,label in [(0,'front'),(-22.5,'rear')]:
        ix=np.flatnonzero((abs(T[:,:,0]).max(1)<1.96)&(abs(T[:,:,2]-zmid).max(1)<3.7)&(T[:,:,1].min(1)>18.7)&(T[:,:,1].max(1)<22.7)&np.char.startswith(MAT,'4902'))
        source=[ix[k] for k in split_components(T[ix])]
        rings=[q for q in source if len(q)==64 and np.ptp(T[q].reshape(-1,3),axis=0)[0]<.4]
        assert len(rings)==1
        rv=np.unique(T[rings[0]].reshape(-1,3),axis=0);origin=rv.mean(0)
        # OBJ has four cross-section corners at each of sixteen hub stations.
        plane=np.linalg.svd(rv-origin,full_matrices=False)[2][-1]
        along=np.cross([1.,0.,0.],plane);along/=np.linalg.norm(along)
        theta=np.arctan2(rv[:,0]-origin[0],(rv-origin)@along);order=np.argsort(theta)
        gaps=np.diff(np.r_[theta[order],theta[order[0]]+2*np.pi])
        start=(np.argmax(gaps)+1)%len(order);order=np.roll(order,-start)
        assert len(order)%4==0
        hub=rv[order].reshape(-1,4,3).mean(1)
        rim=[]
        hood=[i for i in by if tags.get(str(i))==f'funnel_{label}_hood']
        for i in hood:
            v,_=ng.mesh(by[i])
            rim.append(v)
        # The uppermost run for the front cowl is its second 36-panel tier.
        if label=='front':
            hood=sorted(hood)[-36:]
        edges=[];topfaces=[]
        for i in hood:
            v,f=ng.mesh(by[i])
            # From the source builder, upper face is vertices 4..7, with
            # outer and inner edges at the same height. Derive end stations
            # by grouping cross-shell neighbors on the upper face.
            hi=np.arange(4,8) if v[4:,1].mean()>v[:4,1].mean() else np.arange(4)
            high=v[hi]
            topfaces.extend(v[[tri for tri in f if set(tri)<=set(hi)]])
            dist=cdist(high,high);np.fill_diagonal(dist,np.inf)
            nearidx=int(np.argmin(dist[0]));rest=[k for k in range(4) if k not in (0,nearidx)]
            edges.append(np.array([high[[0,nearidx]].mean(0),high[rest].mean(0)]))
        edges=np.array(edges)
        faces=np.asarray(topfaces)
        def seat(p):
            d=edges[:,1]-edges[:,0];t=np.clip(np.sum((p-edges[:,0])*d,1)/np.sum(d*d,1),0,1)
            pts=edges[:,0]+t[:,None]*d
            mid=pts[np.argmin(np.linalg.norm(pts-p,axis=1))]
            a,b,c=faces[:,0],faces[:,1],faces[:,2]
            n=np.cross(b-a,c-a);size=np.maximum(np.sum(n*n,axis=1),1e-18)
            projected=mid-n*(np.sum((mid-a)*n,axis=1)/size)[:,None]
            inside=np.ones(len(n),dtype=bool);candidates=[]
            for s,t in ((a,b),(b,c),(c,a)):
                delta=t-s
                inside &= np.sum(np.cross(delta,projected-s)*n,axis=1)>=-1e-14
                fraction=np.clip(np.sum((mid-s)*delta,axis=1)/np.maximum(np.sum(delta**2,axis=1),1e-18),0,1)
                candidates.append(s+fraction[:,None]*delta)
            points=np.concatenate([projected[inside],*candidates])
            return points[np.argmin(np.linalg.norm(points-mid,axis=1))]
        rods=[]
        def add(a,b,r,kind):
            p=ng.make_round_hull(1,a,r,b,r,color='101010',decimals=8)
            p.set('ignorePhysics','true');rid=edit.append(p,'black_funnel_'+kind,edit.memberships(hood))
            rods.append(rid)
        for a,b in zip(hub,np.roll(hub,-1,axis=0)):add(a,b,.020,'hub')
        spokes=[];errors=[]
        for q in source:
            if len(q)!=16:continue
            pts=np.unique(T[q].reshape(-1,3),axis=0)
            if len(pts)!=12:continue
            ranked=pts[np.argsort(np.linalg.norm(pts-origin,axis=1))]
            if np.linalg.norm(ranked[:4].mean(0)-origin)>.23:continue
            a,k,b=ranked.reshape(3,4,3).mean(1)
            # Source bends buckle back slightly. Sort the two outer sections
            # by their distance to the actual cowl lip, not range from hub.
            if np.linalg.norm(k-seat(k))<np.linalg.norm(b-seat(b)):k,b=b,k
            ringvec=np.roll(hub,-1,axis=0)-hub
            frac=np.clip(np.sum((a-hub)*ringvec,axis=1)/np.sum(ringvec**2,axis=1),0,1)
            picks=hub+frac[:,None]*ringvec
            joint=picks[np.argmin(np.linalg.norm(picks-a,axis=1))]
            end=seat(b)
            add(joint,k,.024,'rib');add(k,end,.024,'rib_tip')
            spokes.append(joint.tolist());errors.append(float(np.linalg.norm(end-b)))
        assert len(spokes)==16 and len(hub)==8 and len(np.unique(np.round(spokes,5),axis=0))==16
        records.append(dict(funnel=label,radials=len(spokes),parts=rods,source_faces=[int(n) for q in rings for n in q],lip_fit_max=float(max(errors))))
    return records

