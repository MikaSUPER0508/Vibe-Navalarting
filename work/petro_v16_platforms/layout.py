from objgeom import *
from shapely.ops import nearest_points
from contact_checks import surveyed_openings
from shapely.geometry import LineString
from shapely import set_precision
stairs=json.loads((D/'stair_runs.json').read_text('utf8'))
levels=sorted(s['y'] for s in P15['floors'])
hatches=defaultdict(list);passages=[]
for j,s in enumerate(stairs):
    h=min(levels,key=lambda v:abs(v-(s['y1']+.026)))
    if s['y1']>19.4 and s['y1']<19.7:h=19.776
    x0,z0,x1,z1=Polygon(s['path']).bounds
    aperture=box(x0-.055,z0-.055,x1+.055,z1+.055)
    for oh,existing,_ in surveyed_openings():
        if oh==h and aperture.intersection(existing).area>.78*existing.area:
            aperture=existing
    landing=min([4.074,*levels],key=lambda v:abs(v-(s['y0']-.15)))
    # The two forecastle ladders terminate at the *outer* platform edge.
    hatches[h].append(aperture)
    passages.append((j,h,landing,aperture))
for h,g,_ in surveyed_openings():hatches[h].append(g)
mask=lambda h:union_all(hatches[h]) if hatches[h] else Polygon()
def landing_space(j,h,l,p):
    rec=stairs[j];start=np.array(rec['start']);end=np.array(rec['end'])
    d=end-start;d/=np.linalg.norm(d);n=np.array([-d[1],d[0]])
    proj=np.array(p.exterior.coords)@d
    for y,sign,center in [(l,-1,start),(h,1,end)]:
        edge=center+d*((proj.min() if sign<0 else proj.max())-center@d)
        pts=[edge+n*.35,edge-n*.35,edge-n*.35+sign*d*.58,edge+n*.35+sign*d*.58]
        yield y,Polygon(pts)
    if h in (17.5755,19.776):
        zone=objplan(h).intersection(box(-1.9,6.25,1.15,7.9))
        yield h,zone
def snapshape(p,t=.004):return with_closed_seams(p,.0006).simplify(t,preserve_topology=True).buffer(0) if not p.is_empty else p
def cells(p):
    return chase_runs(p,min_width=.0003,min_z=.00004)
allmembers={i for s in P15['floors'] for pair in s['base_finish'] for i in pair}
# Only structural building modules can act as broad foundations. Exclude mast struts, pipes, railings and equipment.
strong={i:(e,bounds(e)) for i,e in by.items() if e.get('id') in ('0','701') and i not in allmembers and
       (note(i) in ('longitudinal_superstructure','round_superstructure_base_0','aft_cabin','tower_house','forward_tower_core','tower_neck','forward_upper_aft_case','lower_deckhouse','lower_upper_deckhouse','forward_bridge_level_2','forward_bridge_level_3','forward_lower_bridge','aft_vent') or i in [16491,16492,16493,16164,640,641])}
geo={i:ng.mesh(e)[0] for i,(e,bb) in strong.items()}
def support_ids(y):
 return [i for i,(e,(lo,hi)) in strong.items() if y-.065<=hi[1]<=y+.001 and hi[1]-lo[1]>.15 and flat_top(e,hi[1]).area>.01]
def deck_refs(y,pairs):
 old=closed([flat_top(by[i],y) for i,k in pairs])
 sups=support_ids(y)
 thick=closed([flat_top(by[i],geo[i][:,1].max()) for i in sups])
 if y not in ranks:return old,thick
 # Reconstruct the forward footprint from actual OBJ horizontal faces and roofs.
 # Stop the fore rebuild short of the aft structures, but include the full first funnel base.
 cut=-3.5 if y==8.5755 else 0
 front=box(-13,cut,13,29)
 refer=objplan(y)
 if y==8.5755:
    bases=[footprint(e) for i,e in by.items() if tags.get(str(i))=='funnel_front_barrel']
    refer=closed([refer,*bases])
 if y in (17.5755,22.0755):
    # Outer lip rim of the open platform above the sloping enclosure. Its raised
    # upper edge is wider than the structural floor below; use *floor-height*
    # vertices only, avoid the historical all-height convex envelope.
    tr=ranked[6 if y==17.5755 else 4]
    lo=tr.reshape(-1,3)
    band=lo[(abs(lo[:,1]-y)<.065)]
    if len(band)>4:
        envelope=MultiPoint(band[:,[0,2]]).convex_hull
        refer=closed([refer,envelope])
 return snapshape(closed([old.difference(front),refer.intersection(front),thick.intersection(front)]),.004).difference(mask(y)),thick
def axis(e):
    g=footprint(e).simplify(.001)
    v=np.asarray(g.exterior.coords)[:-1]
    if len(v)==4:
        d=np.linalg.norm(np.roll(v,-1,axis=0)-v,axis=1)
        k=0 if d[0]+d[2]<d[1]+d[3] else 1
        return np.array([(v[k]+v[(k+1)%4])/2,(v[(k+2)%4]+v[(k+3)%4])/2])
    rect=np.array(g.minimum_rotated_rectangle.exterior.coords)[:4];d=np.linalg.norm(np.roll(rect,-1,axis=0)-rect,axis=1);k=int(np.argmin(d))
    return np.array([(rect[k]+rect[(k+1)%4])*.5,(rect[(k+2)%4]+rect[(k+3)%4])*.5])
def stair_solids(edit):
    out=[];rows=[]
    for i,(e,(lo,hi)) in strong.items():
        if e.get('id')!='701':continue
        top=flat_top(e,hi[1]);bot=flat_top(e,lo[1])
        if top.is_empty or top.symmetric_difference(bot).area>max(.002,top.area*.0004):continue
        # If a 50mm intermediate slab used to sit on a cabin, bring the
        # cabin roof up to the nominal deck station. This keeps walkways level.
        topy=next((h for h in levels if i in SUP[h]),hi[1])
        cut=[]
        for j,h,landing,p in passages:
            low=max(lo[1],landing);high=min(topy,h+1.70)
            if high>low+.00005 and top.intersection(p).area>.00002:cut.append((low,high,p,j))
            for station,extra in LANDINGS[j]:
                low=max(lo[1],station);high=min(topy,station+1.70)
                if high>low+.00005 and top.intersection(extra).area>.00002:cut.append((low,high,extra,j))
        if not cut:
            if abs(topy-hi[1])>.0001:
                v=geo[i];t=v.copy();t[abs(t[:,1]-hi[1])<.002,1]=topy
                write_world(edit.by[i],t,v);rows.append(i)
            continue
        ys=sorted({lo[1],topy,*[a for a,b,p,j in cut],*[b for a,b,p,j in cut]})
        new=[]
        for a,b in zip(ys,ys[1:]):
            if b-a<.00002:continue
            remain=top.difference(union_all([p for q,r,p,j in cut if q<=(a+b)/2<=r]))
            if remain.area<.0001:continue
            for cell in cells(remain):new.append(prism(cell,a,b,e))
        if new:
            new.sort(key=lambda p:abs(ng.volume(*ng.mesh(p))),reverse=True)
            edit.replace(i,new[0],'stairwell_solid');extra=[edit.append(p,'stairwell_solid',edit.memberships([i])) for p in new[1:]]
        else:edit.remove([i],'stairwell_solid');extra=[]
        out.append(dict(id=i,extra=extra,stairs=sorted({j for _,_,_,j in cut})))
    return out,rows
SUP={y:support_ids(y) for y in levels}
LANDINGS={j:list(landing_space(j,h,l,p)) for j,h,l,p in passages}

