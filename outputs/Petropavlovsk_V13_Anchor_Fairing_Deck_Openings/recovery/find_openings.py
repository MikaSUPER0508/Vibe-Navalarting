from common import *
from study import T, MAT, OB, V, F
from shapely import affinity
from shapely.ops import nearest_points
from rail_edit import source_upper_guides,nominal_line


def planar_obj(y):
    # Genuine horizontal deck faces from structural, deckhouse and trim
    # materials. Ladder rods often use another material and do not fill holes.
    sel=np.char.startswith(OB,'rsc043_') & ~np.char.startswith(MAT,'4902')
    sel&=np.max(abs(T[:,:,1]-y),axis=1)<.0016
    polys=[Polygon(t[:,[0,2]]) for t in T[sel]]
    region=union_all([p for p in polys if p.area>2e-8],grid_size=GRID)
    return with_closed_seams(region,.0012)


def hole_data(poly):
    return [Polygon(h) for g in polygon_parts(poly) for h in g.interiors if Polygon(h).area>.035]


def steps_near(hole,y):
    x0,z0,x1,z1=hole.bounds
    m=np.char.startswith(OB,'rsc043_') & np.char.startswith(MAT,'c3e3')
    tt=T[m & (T[:,:,1].mean(1)>y-2.7) & (T[:,:,1].mean(1)<y-.02)]
    tt=tt[(tt[:,:,0].mean(1)>x0-.35)&(tt[:,:,0].mean(1)<x1+.35)&
          (tt[:,:,2].mean(1)>z0-.35)&(tt[:,:,2].mean(1)<z1+.35)]
    found={}
    for t in tt:
        if np.ptp(t[:,1])>.003:continue
        p=Polygon(t[:,[0,2]])
        area=p.intersection(hole.buffer(.025)).area
        if area>.004:
            yy=round(float(np.mean(t[:,1])),3)
            found[yy]=found.get(yy,0)+area
    return sorted((k,v) for k,v in found.items() if v>.015)


def probe_rails(y,deck):
    guides,_=source_upper_guides(y)
    rr=[]
    for a,src in guides:
        ab=np.array(a.coords)
        if a.length>7:continue
        edges=ab[np.r_[True,np.linalg.norm(np.diff(ab,axis=0),axis=1)>.05]]
        if len(edges)<2:continue
        mid=a.interpolate(.5,normalized=True)
        if deck.covers(mid) and deck.boundary.distance(mid)>.10:
            rr.append(dict(face=src,len=a.length,xy=ab.tolist(),bounds=list(a.bounds)))
    return rr


def main():
    snapshot()
    root,live=load(SOURCE)
    data=[]
    for spec in PRIOR_BUILD['floors']:
        y=spec['y'];ids=[i for block in spec['pieces'] for i in block['new']]
        floor=with_closed_seams(union_all([flat_top(live[i],y) for i in ids],grid_size=GRID),.001)
        obj=planar_obj(y)
        holes=hole_data(obj)
        # Restrict to actual V12's living/deck area, away from deckhouse roofs
        # and omissions outside the extant structure.
        candidates=[]
        live_rails=[]
        for e in live.values():
            if not e.get('id').isdigit() or not 800<=int(e.get('id'))<=815:continue
            if abs(vec(e,'position')[1]-y)>.018:continue
            line=nominal_line(e)
            if floor.buffer(.06).intersects(line):
                live_rails.append((int(e.get('instanceId')),line))
        for h in holes:
            over=h.intersection(floor)
            if over.area<.025:continue
            rail=[i for i,l in live_rails if l.distance(h)<.19]
            ss=steps_near(h,y)
            record=dict(bbox=list(h.bounds),area=h.area,filled=over.area,shape=list(h.exterior.coords),
                        bordering_live_rails=rail,supporting_horizontal_levels=ss)
            candidates.append(record)
        rs=probe_rails(y,floor)
        print('Y=',y,'deck m²',round(floor.area,2),'OBJ m²',round(obj.intersection(floor.buffer(.2)).area,2),
              'interior holes',[(np.round(q['bbox'],3).tolist(),round(q['area'],3),q['bordering_live_rails'],q['supporting_horizontal_levels']) for q in candidates])
        print('SOURCE NEAR INTERNAL RAILS',[(e['face'],np.round(e['bounds'],3).tolist()) for e in rs])
        data.append(dict(y=y,untreated_holes=candidates,source_internal_rails=rs,floor_ids=ids,
                         current_floor_islands=[list(p.exterior.coords) for p in polygon_parts(floor)]))
    write_json(D/'opening_survey.json',data)


if __name__=='__main__':
    main()
