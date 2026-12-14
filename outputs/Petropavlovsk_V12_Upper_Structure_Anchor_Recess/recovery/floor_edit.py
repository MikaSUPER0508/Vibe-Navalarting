from collections import defaultdict
from model import *
from study import T, MAT, OB
from shapely import make_valid, set_precision
from shapely.geometry import GeometryCollection

FLOOR_SHRINK=.05
BODY_TAGS={
    'lower_deckhouse','lower_upper_deckhouse','forward_lower_bridge',
    'forward_bridge_level_2','forward_bridge_level_3','forward_tower_core',
    'forward_upper_aft_case','aft_cabin','aft_vent','tower_house',
}


def surface_plan(ids,y):
    return with_closed_seams(union_all([flat_top(ORIGINAL[i],y) for i in ids],grid_size=GRID))


def longitudinal_plates(edit, source_ids, poly, y0, y1, reason):
    good=[]
    membership=edit.memberships(source_ids)
    for q in chase_runs(poly):
        p=Polygon(q)
        if p.area<1e-6:continue
        n=edit.append(prism(q,y0,y1,ORIGINAL[source_ids[0]]),reason,membership)
        good.append((n,p))
    model=union_all([p for i,p in good],grid_size=GRID)
    return good,model


def simple_shape(p, tol=.009):
    return with_closed_seams(p).simplify(tol,preserve_topology=True).buffer(0)


def style_groups(edit, ids):
    d=defaultdict(list)
    for i in ids:
        e=ORIGINAL[i]
        k=(canon(e.find('color')),canon(e.find('armor')),e.get('ignorePhysics'),edit.memberships([i]))
        d[k].append(i)
    return list(d.values())


def oval_looks_round(poly):
    if poly.geom_type!='Polygon' or poly.interiors or poly.area<.2:
        return False
    lo=np.array(poly.bounds[:2]);hi=np.array(poly.bounds[2:]);c=(lo+hi)/2;r=(hi-lo)/2
    rad=np.linalg.norm((np.asarray(poly.exterior.coords)-c)/r,axis=1)
    return float(np.quantile(abs(rad-1),.75))<.047 and abs(poly.area/(np.pi*np.prod(r))-1)<.075


def director_platform(edit,y,ids,old,territory):
    # The aft director's OBJ floor is a round platform with a narrow
    # longitudinal approach. Use one type 0 for the disk and let the
    # approach terminate on the disk's real circular edge.
    y0=y-.05
    cx,cz=0.,-28.0875
    low,high=1.,1.161
    for _ in range(20):
        mid=(low+high)*.5
        disk=flat_top(yz_circular((cx,cz),y0,y,mid,mid,ORIGINAL[ids[0]]),y)
        if disk.difference(territory.buffer(.0007)).area<1e-8:
            low=mid
        else:
            high=mid
    part=yz_circular((cx,cz),y0,y,low,low,ORIGINAL[ids[0]])
    disk=flat_top(part,y)
    lead=territory.intersection(box(-.351,-27.30,.351,-25.99)).difference(disk)
    leads,floor=longitudinal_plates(edit,ids,lead,y0,y,'director_platform_approach')
    disk_id=edit.append(part,'round_director_platform_0',edit.memberships(ids))
    edit.remove(ids,'round_director_platform_conversion')
    combined=union_all([floor,disk],grid_size=GRID)
    record=dict(old=ids,new=[disk_id]+[i for i,p in leads],type='0+701',
                material=ORIGINAL[ids[0]].find('color').attrib.copy(),
                source_area=old.area,final_area=combined.area,round_radius_m=low)
    return record,combined


def floor_tier(edit,y,ids):
    data=[]
    template_by={}
    for i in ids:
        v,_=ng.mesh(ORIGINAL[i])
        y0=round(float(v[:,1].min()),4);y1=round(float(v[:,1].max()),4)
        if abs(y-y1)>.00015 or y1-y0>.16 or y1-y0<.001:
            raise ValueError((i,y,y0,y1))
        template_by.setdefault((y0,y1),[]).append(i)
    solid=[]
    before=surface_plan(ids,y)
    # Erode only the level perimeter, not the shared color/plate joins.
    territory=simple_shape(before.buffer(-FLOOR_SHRINK,join_style=2))
    territory=territory.intersection(before.buffer(-FLOOR_SHRINK+.004,join_style=2))
    territory=union_all(polygon_parts(territory,.002),grid_size=GRID)
    if y==16.4625:
        record,after=director_platform(edit,y,ids,before,territory)
        return dict(y=y,source_count=len(ids),result_count=len(record['new']),pieces=[record],
                    original_area=before.area,new_area=after.area,
                    unsupported_outside_original_area=after.difference(before).area,
                    inset_reference_area=territory.area),before,with_closed_seams(after,.0006)
    for (y0,y1),pids in template_by.items():
        round_ids=[]
        for i in pids:
            e=ORIGINAL[i]
            hull=flat_top(e,y)
            vertical=e.get('id')=='0' and abs(ng.rotation(e.find('rotation'))[1,2])>.99999
            neighbors=union_all([flat_top(ORIGINAL[k],y) for k in pids if k!=i],grid_size=GRID) if vertical else GeometryCollection()
            if vertical and oval_looks_round(hull) and hull.intersection(neighbors).area<.001:
                round_ids.append(i)
                data0=e.find('data')
                cx,_,cz=vec(e,'position')
                rx=float(data0.get('backWidth'))/2-FLOOR_SHRINK
                rz=float(data0.get('height'))/2-FLOOR_SHRINK
                p=yz_circular((cx,cz),y0,y1,rx,rz,e)
                edit.replace(i,p,'round_platform_0')
                pp=flat_top(p,y)
                solid.append(pp)
                data.append(dict(old=[i],new=[i],type='0',material=e.find('color').attrib.copy(),
                                 source_area=hull.area,final_area=pp.area))
        pids=[i for i in pids if i not in round_ids]
        if not pids:
            continue
        assigned=GeometryCollection()
        # Preserve the user's repainted tier, and keep the established paint
        # priority if two old triangulated faces shared the same plane.
        for zone in sorted(style_groups(edit,pids),key=lambda s:(ORIGINAL[s[0]].find('color').get('hex')!='503435',min(s))):
            old=surface_plan(zone,y)
            region=union_all(polygon_parts(old.intersection(territory).difference(assigned),.0015),grid_size=GRID)
            region=simple_shape(region,.005).intersection(territory).difference(assigned)
            prisms,output=longitudinal_plates(edit,zone,region,y0,y1,'longitudinal_floor')
            if not prisms and region.area>.006:
                raise ValueError((y,zone,region.area))
            edit.remove(zone,'longitudinal_floor')
            assigned=union_all([assigned,output],grid_size=GRID)
            solid.append(output)
            data.append(dict(old=zone,new=[i for i,p in prisms],type='701',material=ORIGINAL[zone[0]].find('color').attrib.copy(),
                             source_area=old.area,final_area=output.area))
    after=union_all(solid,grid_size=GRID)
    # Numerical closure uses a millimetre at most and only in the analysis,
    # while the real emitted plates still use shared transverse edges.
    after=with_closed_seams(after,.0006)
    return dict(y=y,source_count=len(ids),result_count=sum(len(q['new']) for q in data),pieces=data,
                original_area=before.area,new_area=after.area,
                unsupported_outside_original_area=after.difference(before.buffer(.0005)).area,
                inset_reference_area=territory.area),before,after


def geometrically_flat_prism(e):
    if e.get('id')!='701' or e.get('customPartId') or e.get('mirroredPartId'):
        return False
    v,_=ng.mesh(e)
    if np.ptp(v[:,1])<.12:
        return False
    a=flat_top(e,v[:,1].min());b=flat_top(e,v[:,1].max())
    return b.area>1e-6 and a.symmetric_difference(b).area<max(2e-5,b.area*1e-6)


def rebuild_bodies(edit):
    d=defaultdict(list)
    for i,source in ORIGINAL.items():
        tag=DECK_TAGS.get(str(i))
        if tag not in BODY_TAGS or not geometrically_flat_prism(source):
            continue
        v,f=ng.mesh(source)
        d[(tag,round(v[:,1].min(),4),round(v[:,1].max(),4))].append(i)
    records=[]
    for (tag,y0,y1),ids in d.items():
        # Respect distinct paint and group assignments that the user left on
        # the same house, and keep single well-shaped supports as they are.
        for zone in style_groups(edit,ids):
            orig=surface_plan(zone,y1)
            if not polygon_parts(orig):continue
            curved=polygon_parts(orig)
            circle=len(curved)==1 and oval_looks_round(curved[0]) and len(zone)>2
            if len(zone)==1:
                p=curved[0]
                co=np.array(p.simplify(.0002).exterior.coords)[:-1]
                if len(co)==4 and len(np.unique(np.round(co[:,1],5)))==2:
                    continue
            if circle:
                p=curved[0];lo=np.array(p.bounds[:2]);hi=np.array(p.bounds[2:]);r=(hi-lo)/2;c=(lo+hi)/2
                new=yz_circular(c,y0,y1,*r,ORIGINAL[zone[0]])
                pp=flat_top(new,y1)
                nis=[edit.append(new,'round_superstructure_base_0',edit.memberships(zone))]
            else:
                domain=simple_shape(orig,.007)
                rebuilt,pp=longitudinal_plates(edit,zone,domain,y0,y1,'longitudinal_superstructure')
                nis=[i for i,p in rebuilt]
            if not nis:
                continue
            edit.remove(zone,'longitudinal_superstructure')
            records.append(dict(tag=tag,area_before=orig.area,area_after=pp.area,
                                symmetric_difference_area=orig.symmetric_difference(pp).area,old=zone,new=nis))
    return records


def obj_plans():
    tt=T[np.char.startswith(OB,'rsc043_') & np.char.startswith(MAT,'c3e3')]
    out={}
    for y in set(float(t.split('_')[1]) for t in DECK_TAGS.values() if t.startswith('floor_')):
        t=tt[np.max(abs(tt[:,:,1]-y),axis=1)<.001]
        out[y]=union_all([Polygon(x[:,[0,2]]) for x in t if Polygon(x[:,[0,2]]).area>1e-8],grid_size=GRID)
    return out


def build_floors(edit):
    grouped=defaultdict(list)
    for i,e in ORIGINAL.items():
        tag=DECK_TAGS.get(str(i),'')
        if tag.startswith('floor_'):
            grouped[float(tag.split('_')[1])].append(i)
    # Four hand-built flat roof panels in front of the superstructure carry the
    # user's dark deck paint and can be swept along the ship axis as one plan.
    grouped[6.05].extend([213,214,215,216])
    docs=[];plans={};reference=obj_plans()
    for y,ids in sorted(grouped.items()):
        data,old,new=floor_tier(edit,y,ids)
        docs.append(data);plans[y]=dict(before=old,after=new)
        rp=reference.get(y)
        if rp is not None:
            data['overlap_with_obj_horizontal_faces_m2']=old.intersection(rp).area
            data['obj_horizontal_faces_total_area_near_ship_m2']=rp.area
        print('floor',y,data['source_count'],'->',data['result_count'],
              'area',round(data['original_area'],4),round(data['new_area'],4))
    body=rebuild_bodies(edit)
    print('solid portions',sum(len(x['old']) for x in body),'->',sum(len(x['new']) for x in body))
    return docs,body,plans
