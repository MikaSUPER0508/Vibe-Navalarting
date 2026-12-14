from collections import defaultdict
import math
import xml.etree.ElementTree as ET
from model import *
from study import T
from shapely.geometry import MultiLineString
from shapely.ops import linemerge, nearest_points
from scipy.spatial import cKDTree
from waves import deck_triangles,project_height

RAIL_STYLE=json.loads((D/'rail_prefab_measurements.json').read_text('utf8'))['measurements']
OBJ_BANDS=json.loads((D/'rail_obj_candidates.json').read_text('utf8'))
RAIL_GUIDE=json.loads((D.parent/'petro_v9_rails_center'/'railings.json').read_text('utf8'))
NOMINAL=dict(zip(range(800,816),[1,2,3,5,3,6,9,15]*2))
FULL_RAIL_Y={6.3255:1.025,8.5755:1.035,10.8255:1.025,13.0755:1.025,
              17.5755:1.025,22.0755:1.03,24.3255:1.035,30.75:1.006,33.1395:1.006}
LOW_RAIL_Y={10.188:.7215,16.4625:.641,28.8255:.601}
ROOF_SUPPORTS={
    6.3255:[('lower_deckhouse',6.2755,-45.,-42.45)],
    10.8255:[('aft_cabin',10.806,-32.96,-30.7)],
    22.0755:[('tower_house',22.0755,-18.3,-15.2)],
}


def line_parts(geom,minlen=.001):
    if geom.is_empty:
        return []
    if geom.geom_type=='LineString':
        return [geom] if geom.length>=minlen else []
    if geom.geom_type=='LinearRing':
        return [LineString(geom)] if geom.length>=minlen else []
    if hasattr(geom,'geoms'):
        return [part for g in geom.geoms for part in line_parts(g,minlen)]
    return []


def nominal_line(part):
    p=vec(part,'position')
    half=ng.rotation(part.find('rotation'))[:,2]*vec(part,'scale')[2]*NOMINAL[int(part.get('id'))]*.5
    return LineString([(p-half)[[0,2]],(p+half)[[0,2]]])


def top_axis(record):
    t=T[record['faces']]
    high=t[:,:,1].max()
    lines=[]
    for a,b in zip(t.reshape(-1,3),np.roll(t,-1,axis=1).reshape(-1,3)):
        if min(a[1],b[1])>=high-.0025 and np.linalg.norm((b-a)[[0,2]])>.12:
            lines.append(LineString([a[[0,2]],b[[0,2]]]))
    uni=union_all(lines,grid_size=GRID)
    if uni.is_empty:return []
    lines=line_parts(uni)
    if len(lines)>1:
        lines=line_parts(linemerge(lines))
    return [q.simplify(.026) for q in lines if q.length>=.20]


def source_upper_guides(y):
    short=y in LOW_RAIL_Y
    dh=(LOW_RAIL_Y if short else FULL_RAIL_Y).get(y)
    if dh is None:return [],False
    barrows=[q for q in OBJ_BANDS if q['style']=='bars' and q['material'].startswith('4902') and
             abs(q['center'][0])<10.2 and -45.<q['center'][2]<24.2 and q['max'][1]-q['min'][1]<.052]
    guides=[]
    for b in barrows:
        if abs(b['center'][1]-y-dh)>.034:continue
        # A second parallel rail tier is evidence for exposed rail geometry.
        # This also excludes shelf trim and miscellaneous horizontal bars.
        pair_delta=.372 if y==10.188 else .33
        if y==16.4625:
            if abs(b['center'][0])>1.35 or not -29.8<b['center'][2]<-25.95:
                continue
        elif y!=28.8255:
            candidates=[q for q in barrows if abs(b['center'][1]-q['center'][1]-pair_delta)<.055]
            for q in candidates:
                if (np.max(abs(np.array(b['min'])[[0,2]]-np.array(q['min'])[[0,2]]))<.24 and
                    np.max(abs(np.array(b['max'])[[0,2]]-np.array(q['max'])[[0,2]]))<.24):
                    break
            else:
                continue
        elif b['count']<20:
            # The upper mast's shorter curved guide is a single two-bar rail.
            continue
        for axis in top_axis(b):
            guides.append((axis,b['faces'][0]))
    return guides,short


def basic_rail(a,b,h,color,short=False):
    length=float(np.linalg.norm(b-a))
    family=range(808,816) if short else range(800,808)
    def rating(k):
        scale=length/NOMINAL[k]
        bay_style_penalty=.035 if length>2.65 and k%8<4 else 0.
        return abs(math.log(scale))*1.18+(.18 if scale<.72 or scale>1.28 else 0)+bay_style_penalty
    ident=min(family,key=rating)
    delta=(b-a)/length
    pitch=-math.degrees(math.atan2(delta[1],math.hypot(delta[0],delta[2])))
    yaw=math.degrees(math.atan2(delta[0],delta[2]))
    e=ET.Element('part',id=str(ident))
    ET.SubElement(e,'position',**{k:fmt(q) for k,q in zip('xyz',(a+b)*.5)})
    ET.SubElement(e,'rotation',x=fmt(pitch%360),y=fmt(yaw%360),z='0')
    ET.SubElement(e,'scale',x='1',y=fmt(h/RAIL_STYLE[str(ident)]['model_height']),z=fmt(length/NOMINAL[ident]))
    ET.SubElement(e,'color',hex=color)
    ET.SubElement(e,'armor',value='5')
    return e


def segment_intersections(line, support, max_fit):
    """Keep the marked OBJ openings, clipping away any missing floor."""
    fitted=[]
    outer=support.buffer(max_fit,join_style=2)
    for portion in line_parts(line.intersection(outer),.21):
        coords=np.asarray(portion.coords)
        for a,b in zip(coords[:-1],coords[1:]):
            if np.linalg.norm(b-a)<.16:continue
            direct=LineString([a,b])
            if support.buffer(1e-7).covers(direct):
                fitted.append((direct,direct))
                continue
            av=Point(a);bv=Point(b)
            q0=np.array(nearest_points(av,support)[1].coords)[0] if not support.covers(av) else a
            q1=np.array(nearest_points(bv,support)[1].coords)[0] if not support.covers(bv) else b
            line=LineString([q0,q1])
            for cropped in line_parts(line.intersection(support.buffer(.00005)),.20):
                fitted.append((cropped,direct))
    return fitted


def circle_tracks(y, guides, floors):
    supports=[p for p in polygon_parts(floors) if p.area>3]
    converted=[]
    for poly in supports:
        center=np.array(poly.centroid.coords[0]);rp=math.sqrt(poly.area/np.pi)
        closest=[(axis,i) for axis,i in guides if np.linalg.norm(np.array(axis.centroid.coords[0])-center)<.9]
        for axis,i in closest:
            c=np.array(axis.coords)-center
            dist=np.linalg.norm(c,axis=1)
            if dist.min()<.6:continue
            new=center+(rp-.052)*c/dist[:,None]
            # Source rings are already chorded. A 26 mm simplification keeps
            # the small entrance on each working platform.
            converted.append((LineString(new).simplify(.057),i,axis))
    return converted


def place_existing(edit, part, i, support):
    line=nominal_line(part)
    if support.buffer(.00001).covers(line):
        return line,0.
    xy=np.asarray(line.coords);d=xy[1]-xy[0];d/=np.linalg.norm(d)
    normal=np.array([-d[1],d[0]])
    attempts=[]
    for f in np.arange(-.145,.1451,.005):
        for l in (0.,-.025,.025,-.05,.05,-.075,.075):
            move=normal*f+d*l
            candidate=LineString(xy+move)
            if support.buffer(.0001).covers(candidate):
                attempts.append((np.linalg.norm(move),move,candidate))
    if not attempts:
        return line,0.
    distance,change,fitted=min(attempts,key=lambda q:q[0])
    e=copy.deepcopy(part)
    pos=vec(e,'position');pos[[0,2]]+=change
    for tag,x in zip('xyz',pos):e.find('position').set(tag,fmt(x))
    edit.replace(i,e,'existing_rail_foot_setback')
    return fitted,float(distance)


def keep_wall_remainder(edit, i, poly, reason):
    e=ORIGINAL[i];v,_=ng.mesh(e);y0=float(v[:,1].min());y1=float(v[:,1].max())
    added=[]
    for island in polygon_parts(poly,.006):
        for q in chase_runs(island.simplify(.003),min_width=.008,min_z=.002):
            if Polygon(q).area>.004:
                added.append(edit.append(prism(q,y0,y1,e),reason,edit.memberships([i])))
    return added


def real_roof_supports(edit,body_changes,y,occupied):
    for tag,alt_y,z0,z1 in ROOF_SUPPORTS.get(y,[]):
        ids=[i for i in edit.by if DECK_TAGS.get(str(i))==tag]
        ids.extend(i for block in body_changes if block['tag']==tag for i in block['new'])
        surfaces=union_all([flat_top(edit.by[i],alt_y) for i in ids],grid_size=GRID)
        band=with_closed_seams(surfaces,.0006).intersection(box(-14,z0,14,z1))
        band=band.difference(occupied)
        if band.area>.02:
            yield alt_y,band,ids


def upper_rails(edit,plans,body_changes):
    docs=[];new_guides={}
    all_existing=[(i,p) for i,p in ORIGINAL.items() if p.get('id').isdigit() and int(p.get('id')) in NOMINAL]
    for y,plan in sorted(plans.items()):
        base=plan['after'];keepout=[]
        support=base.buffer(-.027,join_style=2)
        if support.is_empty:continue
        existing=[]
        for i,p in all_existing:
            if abs(vec(p,'position')[1]-y)>.013:continue
            path,displacement=place_existing(edit,p,i,support)
            keepout.append(path.buffer(.11,cap_style=1))
            existing.append(dict(id=i,shift_m=displacement,base_supported=bool(support.buffer(.0001).covers(path))))
        paths,short=source_upper_guides(y)
        if y==10.188:
            eligible=circle_tracks(y,paths,base)
        else:
            eligible=[(axis,i,axis) for axis,i in paths]
        roof_regions=list(real_roof_supports(edit,body_changes,y,base))
        regions=[(y,base,[])]+roof_regions
        masks=union_all(keepout,grid_size=GRID)
        wallzones=[];rails=[];used=[]
        for deck_y,deck_area,roof_ids in regions:
            support=deck_area.buffer(-.027,join_style=2)
            if support.is_empty:continue
            region_masks=union_all([masks]+[s.buffer(.06) for s in used],grid_size=GRID)
            for path,fi,original in eligible:
                for section in line_parts(path.difference(region_masks),.21):
                    for fitted,direct in segment_intersections(section,support,.27):
                        if fitted.length<.205:continue
                        c=np.array(fitted.coords)[[0,-1]]
                        n=max(1,math.ceil(fitted.length/14.7))
                        cuts=np.linspace(c[0],c[-1],n+1)
                        height=(.66 if y==16.4625 else .70) if short else 1.045
                        for a,b in zip(cuts[:-1],cuts[1:]):
                            aa=np.array([a[0],deck_y-.006,a[1]]);bb=np.array([b[0],deck_y-.006,b[1]])
                            p=basic_rail(aa,bb,height+y-deck_y,'6F7275',short)
                            i=edit.append(p,'obj_upper_native_rail',('4','9'))
                            rails.append(dict(id=i,source_face=int(fi),type=p.get('id'),a=aa.tolist(),b=bb.tolist(),
                                              support_height=deck_y,support_roof_ids=roof_ids,
                                              axis_support_overlap=fitted.intersection(deck_area).length/fitted.length))
                        wallzones.append(fitted.buffer(.22 if y!=10.188 else .24,cap_style=1))
                        wallzones.append(direct.buffer(.15,cap_style=1))
                        used.append(fitted)
        # If an original source hoop became open railing, remove the old
        # placeholder rim where the new native rails cover it.
        corridor=union_all(wallzones,grid_size=GRID)
        removed=[];remainder=[]
        for i,p in ORIGINAL.items():
            if DECK_TAGS.get(str(i))!=f'bulwark_{y}' or i not in edit.by:continue
            pp=footprint(p)
            hit=pp.intersection(corridor).area
            if hit<max(.003,.2*pp.area):continue
            remaining=pp.difference(corridor)
            edit.remove([i],'old_solid_at_obj_rail')
            removed.append(i)
            if y!=10.188 and hit/pp.area<.93:
                remainder.extend(keep_wall_remainder(edit,i,remaining,'retained_solid_wall_end'))
        docs.append(dict(y=y,reference_runs=len(paths),new_rail_records=rails,original_user_rails=existing,
                         solid_placeholders_removed=removed,solid_wall_end_parts=remainder))
        new_guides[y]=used
        print('upper rails',y,'runs',len(paths),'new',len(rails),'wall pieces',len(removed),'end pieces',len(remainder),'manual',existing)
    return docs


def hull_radius_search():
    posts=[q for q in OBJ_BANDS if q['style']=='post' and
           q['material'][:4] in ('eb8b','e0d1','11cd')]
    return cKDTree(np.array([q['min'] for q in posts])[:,[0,2]])


def top_bar(p):
    v,f=ng.mesh(p)
    return np.array([v[:24].mean(0),v[24:].mean(0)])


def main_deck_rails(edit):
    # Corresponding prefab rails follow the existing V9 guide only where the
    # Petropavlovsk OBJ itself shows practical stanchions on that run.
    rows={r['instanceId']:r for r in RAIL_GUIDE if r['instanceId'] in ORIGINAL and ORIGINAL[r['instanceId']].get('id')=='0'}
    tree=hull_radius_search()
    deck=deck_triangles()
    replaced=[];created=[];chosen=[]
    nominal=dict()
    for i,row in rows.items():
        if row['kind']!='railing_bar' or row.get('rail_height')!=1.075:continue
        p=ORIGINAL[i]
        points=top_bar(p)
        if points[:,2].max()>=102.37 and points[:,2].min()<=107.13:
            # The anchor request is confined to the dark liner; keep the
            # already placed deck edge rails that terminate at this recess.
            continue
        xy=points[:,[0,2]];line=LineString(xy)
        sample=np.linspace(xy[0],xy[1],max(4,math.ceil(line.length/.8)))
        dist=tree.query(sample)[0]
        if np.quantile(dist,.65)>1.95:continue
        triple=[j for j in (i,i-2,i-4) if j in rows and rows[j]['kind']=='railing_bar']
        if len(triple)!=3:continue
        base=points.copy();base[:,1]-=1.075
        zz=base[:,2]
        surface=deck[(np.max(deck[:,:,2],axis=1)>min(zz)-.02)&(np.min(deck[:,:,2],axis=1)<max(zz)+.02)]
        old_base=base[:,1].copy()
        for k in range(2):
            read=project_height(base[k,[0,2]],surface)
            if read is not None and abs(read-base[k,1])<.115:
                base[k,1]=read
        base[:,1]-=.014
        part=basic_rail(base[0],base[1],1.095,ORIGINAL[i].find('color').get('hex'))
        nominal[i]=(line,base)
        rid=edit.append(part,'obj_main_deck_native_rail',edit.memberships(triple))
        replaced.extend(triple);chosen.append(i)
        created.append(dict(id=rid,removed_bars=triple,source_post_distance_q65=float(np.quantile(dist,.65)),
                            a=base[0].tolist(),b=base[1].tolist()))
    chosen_lines=union_all([q[0].buffer(.065) for q in nominal.values()],grid_size=GRID)
    surviving=[]
    for i,r in rows.items():
        if r.get('rail_height')==1.075 and i not in chosen:
            surviving.append(LineString(top_bar(ORIGINAL[i])[:,[0,2]]).buffer(.08))
    remaining=union_all(surviving,grid_size=GRID)
    posts=[]
    for i,r in rows.items():
        if r['kind']!='railing_post':continue
        p=Point(vec(ORIGINAL[i],'position')[[0,2]])
        if chosen_lines.covers(p) and not remaining.covers(p):
            posts.append(i)
    edit.remove(sorted(set(replaced)),'source_matched_main_deck_bars')
    edit.remove(posts,'source_matched_main_deck_posts')
    print('main rails',len(created),'replaced rods/posts',len(replaced),len(posts),'remaining spans',len(surviving))
    return dict(new_rails=created,removed_posts=posts,matched_runs=len(created),untouched_runs=len(surviving))
