from base import *
from shapely.ops import nearest_points
from shapely.geometry import GeometryCollection
from check_and_snap import write_world
from survey import same_geometry
from contact_checks import surveyed_openings

holes=json.loads((WD.parent/'petro_v12_openings_fair_20261121/build.json').read_text('utf8'))['opening_panels']
previous=load(AUD/'input.na')[1]
baseline=load(P/'candidate.na')[1]

def true_arcs(poly):
    # Resolve a contiguous run with an approximately constant radius and at least
    # a half turn. Short chamfers, independent straight walls and hatches are excluded.
    arcs=[]
    for island in polygon_parts(poly,.01):
        q=np.asarray(island.simplify(.015).exterior.coords)[:-1]
        N=len(q)
        if N<7:continue
        for k in range(N):
            for size in range(min(32,N),5,-1):
                a=q[(k+np.arange(size))%N];u=a.mean(0);p=a-u
                c0=np.linalg.lstsq(np.c_[2*p,np.ones(size)],np.sum(p*p,1),rcond=None)[0][:2]
                v=p-c0;r=np.linalg.norm(v,axis=1)
                if r.mean()<.22 or r.mean()>12 or np.max(abs(r-r.mean()))>max(.035,r.mean()*.025):continue
                angles=np.diff(np.unwrap(np.arctan2(v[:,1],v[:,0])))
                if min(abs(angles))<.04 or max(abs(angles))>.88 or min(angles)*max(angles)<=0 or abs(angles.sum())<np.deg2rad(151):continue
                arcs.append(LineString(a));break
    return union_all(arcs) if arcs else GeometryCollection()

def perimeter_wall_ids(y):
    result={int(i) for i,t in tags.items() if t==f'bulwark_{y}' and int(i) in by}
    for rec in report['upper_rails']:
        if rec['y']==y:result.update(set(rec['solid_wall_end_parts'])&by.keys())
    # User-built mirrored replacements may have new IDs and distinct attributes.
    for i in by.keys()-previous.keys():
        e=by[i]
        if e.get('id')!='701':continue
        lo,hi=bounds(e)
        if abs(lo[1]-y)<.17 and .65<hi[1]-lo[1]<1.35 and footprint(e).area/max(np.ptp([lo[0],hi[0]]),hi[2]-lo[2],.001)<.25:
            result.add(i)
    return result

def closed(plans):
    return with_closed_seams(union_all(plans,grid_size=GRID),.0003)

def do_floors(edit):
    data=[];eligible=set()
    for tier in report['floors']:
        y=float(tier['y'])
        # Separate hand-made fitting on the forecastle, outside the superstructure.
        if y==6.05:
            continue
        list0=[i for s in tier['pieces'] for i in s['new']]
        ids=[j for i in list0 for j in [i,*holes.get(str(i),{}).get('additional_ids',[])] if j in by]
        old_ids=[i for s in tier['pieces'] for i in s['old']]
        original=closed([flat_top(pre[i],y) for i in old_ids])
        current=closed([flat_top(by[i],y) for i in ids])
        arcs=true_arcs(original)
        walls=perimeter_wall_ids(y)
        wallplan=closed([footprint(by[i]) for i in walls]) if walls else GeometryCollection()
        fixed={i for i in ids if marker(by[i]) or by[i].get('id')=='0' or (i in previous and not same_geometry(by[i],previous[i]))}
        apertures=[a for h,a,_ in surveyed_openings() if h==y]
        for i in ids:
            if any(footprint(by[i]).distance(a)<.003 for a in apertures):fixed.add(i)
        if y in (10.188,16.4625):fixed.update(ids)
        # The marked single plate already has its own surface. Retain the true openings,
        # freehand changes, circular assemblies, and the actual prismatic bodies below.
        locked=closed([footprint(by[i]) for i in fixed]) if fixed else GeometryCollection()
        edges=union_all([p.exterior for p in polygon_parts(original,.001)])
        current_edges=union_all([p.exterior for p in polygon_parts(current,.001)])
        xy_map={}
        # Reference corners are used only for mitered outside corners. Shared
        # edges move together and wrongly stretched thin cells veto that whole move.
        corners=[]
        for p in polygon_parts(original,.003):
            ring=np.asarray(p.simplify(.002).exterior.coords)[:-1]
            for j,a in enumerate(ring):
                b=a-ring[j-1];c=ring[(j+1)%len(ring)]-a
                if np.linalg.norm(b)>.08 and np.linalg.norm(c)>.08 and abs(b[0]*c[1]-b[1]*c[0])>.20*np.linalg.norm(b)*np.linalg.norm(c):corners.append(a)
        corners=np.asarray(corners)
        def shift(xz):
            key=tuple(np.round(xz,4))
            if key in xy_map:return xy_map[key]
            p=Point(xz);out=np.zeros(2)
            if current_edges.distance(p)<.001 and .006<edges.distance(p)<.09:
                if not any((not g.is_empty and g.distance(p)<tol) for g,tol in [(locked,.006),(wallplan,.001),(arcs,.14)]):
                    target=np.asarray(nearest_points(p,edges)[1].coords[0])
                    if len(corners):
                        k=np.argmin(np.linalg.norm(corners-xz,axis=1))
                        if np.linalg.norm(corners[k]-xz)<.084:target=corners[k]
                    out=target-xz
            xy_map[key]=out
            return out
        src={i:ng.mesh(by[i])[0] for i in ids if i not in fixed}
        for i,v in src.items():
            for a in v:shift(a[[0,2]])
        def proposed(i):
            v=src[i].copy()
            for a in v:a[[0,2]]+=xy_map[tuple(np.round(a[[0,2]],4))]
            return v
        # Preserve the winding/width even for very short pre-existing slivers.
        for it in range(12):
            rejected=set()
            for i,v in src.items():
                t=proposed(i);f=ng.F
                n0=np.cross((v[f[:,1]]-v[f[:,0]]),(v[f[:,2]]-v[f[:,0]]))
                n1=np.cross((t[f[:,1]]-t[f[:,0]]),(t[f[:,2]]-t[f[:,0]]))
                norms=np.linalg.norm(n0,axis=1)
                if np.any(np.sum(n0*n1,axis=1)[norms>1e-8]<.2*norms[norms>1e-8]**2):
                    rejected.update(tuple(np.round(a[[0,2]],4)) for a in v)
            if not rejected:break
            for key in rejected:xy_map[key]=np.zeros(2)
        out=[];resized=[];lowered=[];protected=[]
        for i in sorted(walls):
            v,_=ng.mesh(by[i])
            if by[i].get('id')!='701' or (not arcs.is_empty and arcs.buffer(.14).covers(footprint(by[i]).representative_point())):
                protected.append(i);continue
            target=y-.112;lo=v[:,1].min();sel=v[:,1]<lo+.002
            if target<lo-.001 and sel.sum()==4:
                t=v.copy();t[sel,1]-=(lo-target)
                write_world(edit.by[i],t,v);lowered.append(i)
        for i in ids:
            e=edit.by[i]
            if y in (10.188,16.4625) or e.get('id')=='0':continue
            if i in src:
                t=proposed(i);v=src[i]
                if np.max(abs(t-v))>1e-7:
                    write_world(e,t,v);resized.append(i)
            v,_=ng.mesh(e)
            if max(abs(v[:,1].max()-y),abs(v[:,1].min()-(y-.05)))>.003:raise ValueError((i,y,v[:,1]))
            # For a whole curved platform use the existing model and its guardrail.
            if i==15968:
                # The user's 0.05 m example had a 4.5 mm gap under its finish.
                p=edit.by[657];old,_=ng.mesh(p)
                pos=p.find('position');pos.set('y',fmt(float(pos.get('y'))+y-old[:,1].min()))
                out.append([i,657]);continue
            # Clone the actual top of this plate, but use a strictly common plane
            # at the base/finish interface (including the freehand purple example).
            overlay=copy.deepcopy(e)
            vcap=v.copy();lower=v[:,1]<y-.025
            # A handful of manual edits changed individual bottom corners. Map the
            # two surfaces from the *top* using the native face adjacency.
            if np.all(lower[:4]) and not np.any(lower[4:]):vcap[:4]=v[4:];vcap[4:,1]+=.05
            elif np.all(lower[4:]) and not np.any(lower[:4]):vcap[4:]=v[:4];vcap[:4,1]+=.05
            else:
                top=v[~lower]
                for j in np.flatnonzero(lower):vcap[j]=top[np.argmin(np.linalg.norm(top[:,[0,2]]-v[j,[0,2]],axis=1))]
                vcap[~lower,1]+=.05
            write_world(overlay,vcap,v)
            overlay.find('color').set('hex','503435')
            if color(e)=='503435':e.find('color').set('hex','687C88')
            k=edit.append(overlay,'editable_deck_finish',edit.memberships([i]))
            out.append([i,k])
        eligible.update(lowered);eligible.update(src)
        data.append(dict(y=y,base_finish=out,restored_floor_edges=resized,lowered_walls=lowered,arc_walls_frozen=protected,arc_length=arcs.length,existing_disks_or_round_assemblies=[i for i in ids if by[i].get('id')=='0' or y in (10.188,16.4625)]))
    return data,eligible

