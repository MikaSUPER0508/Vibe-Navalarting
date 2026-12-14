from pathlib import Path
import copy
import hashlib
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

import build_v2 as B
import orientation as O

D = Path(__file__).resolve().parent
PROJECT = D.parents[1]
OUT = PROJECT / 'OUTPUT'
INPUT = OUT / 'Grozovoi_V2_Marked_Input.na'
REFERENCE = OUT / 'Grozovoi_V2.na'
MODEL = OUT / 'Grozovoi_V3.na'
PETRO = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/USSR Petropavlovsk.na'
MARKS = {'00FF00', '0000FF', 'FF0000', 'FFFF00'}
HULL = '788994'
DECK = '535F67'
ANCHOR = '22282B'
PRE = B.N.PRE


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fmt(value):
    return format(float(np.float32(value)), '.9g')


def part_groups(ship):
    return {group.get('name'): group for group in ship.findall('./partGroups/group')}


def read_world_points(part):
    mesh = B.N.mesh(part)
    if mesh is None:
        raise ValueError(f'Unsupported part geometry {part.get("instanceId")}')
    return mesh[0]


def remove_parts(ship, ids):
    ids = {int(i) for i in ids}
    for part in list(ship.findall('part')):
        if int(part.get('instanceId')) in ids:
            ship.remove(part)
    for group in list(ship.findall('./partGroups/group')):
        old = [int(i) for i in group.get('ids', '').split(',') if i]
        kept = [i for i in old if i not in ids]
        if not kept:
            ship.find('partGroups').remove(group)
            continue
        group.set('ids', ','.join(map(str, kept)))
        if int(group.get('primary', '-1')) not in kept:
            group.set('primary', str(kept[0]))


def add_group_part(ship, part, group_name):
    part_groups_node = ship.find('partGroups')
    group = next((g for g in part_groups_node.findall('group') if g.get('name') == group_name), None)
    if group is None:
        order = ['Hull Midbody', 'Deck', 'Stern Hull', 'Bow Hull', 'Anchor Recesses',
                 'Upper Screens', 'Hull Fittings', 'Bow Anchors', 'Deck Edges', 'Shafts and Rudder']
        index = order.index(group_name)
        group = ET.Element('group', name=group_name, hotkey=str((index + 1) % 10),
                           primary=part.get('instanceId'), ids='')
        part_groups_node.append(group)
    ids = [int(i) for i in group.get('ids', '').split(',') if i]
    ids.append(int(part.get('instanceId')))
    group.set('ids', ','.join(map(str, ids)))
    if not group.get('primary') or int(group.get('primary')) not in ids:
        group.set('primary', str(ids[0]))
    ship.insert(list(ship).index(part_groups_node), part)


def make_701(points, instance_id, color, armor='12'):
    vertices = np.asarray(points, dtype=float)
    volume = B.N.volume(vertices, B.N.F)
    if volume < 0:
        vertices = vertices[[1, 0, 3, 2, 5, 4, 7, 6]]
        volume = B.N.volume(vertices, B.N.F)
    if volume <= 1e-9:
        raise ValueError(('Invalid 701 volume', instance_id, volume))
    try:
        vertices = B.orient(vertices)
    except ValueError:
        candidates=vertices[O.EXACT]
        delta=candidates[:,:4,2].mean(1)-candidates[:,4:,2].mean(1)
        forward=B.unit(B.normal(candidates[:,B.N.F[:2]])).sum(1)[:,2]
        jacobian=np.asarray([B.jacobian_min(q[:4],q[4:]) for q in candidates])
        valid=(delta>1e-8)&(forward>1e-8)&(jacobian>=-3e-9)
        if not np.any(valid):
            raise ValueError(('No non-folded forward 701 winding',instance_id,vertices.tolist()))
        vertices=candidates[np.flatnonzero(valid)[np.argmax(forward[valid])]]
    if B.jacobian_min(vertices[:4], vertices[4:]) < -3e-9:
        raise ValueError(('Folded 701', instance_id))
    pivot = np.round(vertices.mean(0) * 4) / 4
    local = vertices - pivot
    part = ET.Element('part', id='701', instanceId=str(instance_id))
    ET.SubElement(part, 'vertexData', **{
        prefix + axis: fmt(local[index, axis_index])
        for index, prefix in enumerate(PRE)
        for axis_index, axis in enumerate('xyz')
    }, sym='None')
    ET.SubElement(part, 'position', **{axis: fmt(pivot[index]) for index, axis in enumerate('xyz')})
    ET.SubElement(part, 'rotation', x='0', y='0', z='0')
    ET.SubElement(part, 'scale', x='1', y='1', z='1')
    ET.SubElement(part, 'color', hex=color, gloss='0')
    ET.SubElement(part, 'armor', value=armor)
    return part


def prism_between_sections(front, back, instance_id, color, armor='12'):
    front = np.asarray(front, dtype=float)
    back = np.asarray(back, dtype=float)
    points = np.concatenate([front, back])
    return make_701(points, instance_id, color, armor)


def split_blue_segments(ship, parts, source_ids, next_id):
    groups = part_groups(ship)
    marked_ids = list(source_ids)
    hull_group = groups['Hull Midbody']
    group_ids = [int(i) for i in hull_group.get('ids', '').split(',') if i]
    added = []
    for instance_id in marked_ids:
        part = parts[instance_id]
        vertex_data = part.find('vertexData')
        original = np.asarray([[float(vertex_data.get(prefix + axis)) for axis in 'xyz']
                               for prefix in PRE])
        middle = (original[:4] + original[4:]) / 2
        first = copy.deepcopy(part)
        second = copy.deepcopy(part)
        first_data = first.find('vertexData')
        second_data = second.find('vertexData')
        for index, prefix in enumerate(PRE):
            row = original[index] if index < 4 else middle[index - 4]
            row_second = middle[index] if index < 4 else original[index]
            for axis_index, axis in enumerate('xyz'):
                first_data.set(prefix + axis, fmt(row[axis_index]))
                second_data.set(prefix + axis, fmt(row_second[axis_index]))
        second.set('instanceId', str(next_id))
        ship.insert(list(ship).index(ship.find('partGroups')), first)
        ship.insert(list(ship).index(ship.find('partGroups')), second)
        group_ids.append(instance_id)
        group_ids.append(next_id)
        added.append(next_id)
        next_id += 1
    hull_group.set('ids', ','.join(map(str, group_ids)))
    return next_id, added, marked_ids


def set_belt_top_to_deck(part):
    data = part.find('vertexData')
    position = part.find('position')
    rotation = part.find('rotation')
    scale = part.find('scale')
    if any(abs(float(rotation.get(a))) > 1e-7 for a in 'xyz') or any(
            abs(float(scale.get(a))-1) > 1e-7 for a in 'xyz'):
        raise ValueError('Unexpected transform on green belt part 120')
    for prefix, z, y in [('a', 23.0, 3.5328), ('b', 23.0, 3.5328),
                         ('i', 18.0, 3.4785), ('ii', 18.0, 3.4785)]:
        data.set(prefix + 'y', fmt(y - float(position.get('y'))))
    part.find('color').set('hex', HULL)


def screen_panel(sign, z0, z1, x0, x1, y0, y1, top0, top1, instance_id):
    thickness = .0265
    x0_out, x1_out = sign*x0, sign*x1
    x0_in, x1_in = sign*(x0-thickness), sign*(x1-thickness)
    outer=np.array([[x0_out,top0,z0],[x1_out,top1,z1],
                    [x1_out,y1,z1],[x0_out,y0,z0]])
    inner=outer.copy()
    inner[:,0]=np.where(inner[:,0]>=0,inner[:,0]-thickness,inner[:,0]+thickness)
    return make_701(np.concatenate([outer[[0,1,3,2]],inner[[0,1,3,2]]]),instance_id,HULL)


def deck_lip(sign, z0, z1, x0, x1, y0, y1, instance_id):
    width = .10
    height = .065
    inner0 = sign*(x0-.06)
    inner1 = sign*(x1-.06)
    outer0 = sign*(x0-.06-width)
    outer1 = sign*(x1-.06-width)
    front = np.array([[outer0, y0+height, z0], [inner0, y0+height, z0],
                      [outer0, y0, z0], [inner0, y0, z0]])
    back = np.array([[outer1, y1+height, z1], [inner1, y1+height, z1],
                     [outer1, y1, z1], [inner1, y1, z1]])
    return make_701(np.concatenate([front, back]), instance_id, DECK)


def add_green_transition(ship, next_id):
    remove_ids = {1045, 1046, 1047, 1048, 1051, 1052, 1563, 1564, 1565, 1566, 1567}
    remove_parts(ship, remove_ids)
    stations = [
        (14.8665, 6.699, 3.4785, 4.5465),
        (19.5015, 6.6975, 3.4785, 4.8240),
        (22.2328, 6.6375, 3.5565, 4.8615),
        (24.5280, 6.6510, 3.5565, 3.92),
    ]
    screen_ids=[]
    for sign in (1, -1):
        for a, b in zip(stations, stations[1:]):
            part=screen_panel(sign,a[0],b[0],a[1],b[1],a[2],b[2],a[3],b[3],next_id)
            add_group_part(ship,part,'Upper Screens')
            screen_ids.append(next_id);next_id+=1
        for a,b in zip(stations,stations[1:]):
            part=deck_lip(sign,a[0],b[0],a[1],b[1],a[2],b[2],next_id)
            add_group_part(ship,part,'Deck Edges')
            screen_ids.append(next_id);next_id+=1
    return next_id, sorted(remove_ids), screen_ids


def resample_profile(profile, count):
    profile=np.asarray(profile,dtype=float)
    keep=np.r_[True,np.linalg.norm(np.diff(profile[:,:2],axis=0),axis=1)>1e-7]
    profile=profile[keep]
    distance=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(profile[:,:2],axis=0),axis=1))]
    target=np.linspace(0.,distance[-1],count)
    return np.column_stack([np.interp(target,distance,profile[:,axis]) for axis in range(3)])


def mirror_ring(positive):
    positive=np.asarray(positive,dtype=float)
    negative=positive[::-1].copy()
    negative[:,0]*=-1
    return np.concatenate([positive,negative])


def fore_ring(z):
    section, deck, rim = B.top_cut(float(z))
    deck_points=deck.reshape(-1,3)
    center_hits=B.cross_values(deck,0,0.,1)
    center_y=float(np.max(center_hits)) if len(center_hits) else float(rim[1])
    top_y=min(center_y,float(rim[1]))-.08
    bottom_y=float(section[:,:,1].min())+.02
    levels=np.linspace(top_y,bottom_y,15)
    widths=[]
    for y in levels:
        hits=B.cross_values(section,1,float(y),0)
        widths.append(float(np.max(hits)) if len(hits) else float('nan'))
    widths=np.asarray(widths)
    valid=np.isfinite(widths)
    widths=np.interp(np.arange(len(widths)),np.flatnonzero(valid),widths[valid])
    side=np.column_stack([widths,levels,np.full(len(levels),float(z))])
    return mirror_ring(side)


def aft_ring(z):
    if z < -64.10:
        segment,_,rim=B.top_cut(float(z))
        bottom=float(segment[:,:,1].min())
        levels=np.linspace(bottom+.005,float(rim[1]),15)
        widths=[]
        for y in levels:
            hits=B.cross_values(segment,1,float(y),0)
            widths.append(float(np.max(hits)) if len(hits) else .04)
        profile=np.column_stack([np.maximum(widths,.015),levels,np.full(len(levels),float(z))])
        return mirror_ring(profile[::-1])
    reference=B.SAVED['side2']
    fractions=reference[:7,0]/reference[6,0]
    top_fractions=(reference[7:10,1]-reference[6,1])/(reference[-1,1]-reference[6,1])
    side, deck=B.fair_stern_row(float(z),fractions,top_fractions)
    side=resample_profile(side[::-1],15)
    side[:,2]=float(z)
    return mirror_ring(side)


def make_freeform(rings, instance_id, color):
    template_part=next(p for p in ET.parse(PETRO).findall('./ship/part') if p.get('id')=='1669')
    payload=json.loads(template_part.findtext('./advancedHullDesign/payload'))
    points=np.asarray(rings,dtype=float)
    center=(points.max(axis=(0,1))+points.min(axis=(0,1)))/2
    axis_scale=np.maximum(np.ptp(points.reshape(-1,3),axis=0),.1)
    columns=points.shape[1]
    semantics=['None']*columns
    semantics[0],semantics[columns//2-1],semantics[columns//2],semantics[-1]=[
        'RightDeckEdge','RightBottomEdge','LeftBottomEdge','LeftDeckEdge']
    shape={'axisScale':dict(zip('xyz',axis_scale.tolist())),
           'columns':[{'id':i+1,'mirrorColumnId':columns-i,'semantic':semantics[i]} for i in range(columns)],
           'rings':[],'nextPointId':len(points)*columns+1,'nextRingId':len(points)+1,'nextColumnId':columns+1}
    for ri, ring in enumerate(points):
        controls=[]
        for ci, point in enumerate((ring-center)/axis_scale):
            controls.append({'id':ri*columns+ci+1,'modelPosition':dict(zip('xyz',np.round(point,8).tolist())),
                             'longitudinalCorner':bool(ri in (0,len(points)-1) or
                                                    (color==HULL and points[ri,0,2]<=-64.24)),
                             'circumferentialCorner':ci in (0,columns//2-1,columns//2,columns-1),
                             'isFixed':False})
        shape['rings'].append({'id':ri+1,'points':controls})
    payload['shape']=shape
    payload['edit']['mirrorEnabled']=True
    payload['collision']={'zSegments':6,'yLayers':4,'mergeAdjacent':True}
    payload['armor']={'baseMillimetres':12.,'nextRegionId':1,'deckPresetRoleId':-1,'beltPresetRoleId':-1,'regions':[]}
    for key in ('deck','side','waterline','bottom'):
        paint=payload['appearance'][key+'Paint']['color']
        paint.update(r=int(color[0:2],16)/255,g=int(color[2:4],16)/255,b=int(color[4:6],16)/255,a=1.)
    part=ET.Element('part',id='1669',instanceId=str(instance_id))
    design=ET.SubElement(part,'advancedHullDesign',formatVersion='5')
    ET.SubElement(design,'payload').text=json.dumps(payload,separators=(',',':'))
    ET.SubElement(part,'position',**{a:fmt(center[i]) for i,a in enumerate('xyz')})
    ET.SubElement(part,'rotation',x='0',y='0',z='0')
    ET.SubElement(part,'scale',x='1',y='1',z='1')
    ET.SubElement(part,'color',hex=color,gloss='0')
    ET.SubElement(part,'armor',value='12')
    return part


def source_anchor_parts(start_id):
    source=B.V[np.concatenate([B.C[key] for key in
                               ['bow7','bow62','bow22','bow49','bow24','bow51','bow221','bow240','bow243']])]
    points=np.unique(source.reshape(-1,3),axis=0)
    center=points.mean(0)
    _,_,axes=np.linalg.svd(points-center,full_matrices=False)
    axis=axes[0]
    if axis[1]<0:
        axis=-axis
    axis=B.unit(axis)
    local_x=np.array([1.,0.,0.])-axis*axis[0]
    local_z=B.unit(np.cross(local_x,axis))
    local_x=B.unit(np.cross(axis,local_z))
    rotation=np.column_stack([local_x,axis,local_z])
    output=[];next_id=start_id
    for side in (1,-1):
        mirror=np.diag([side,1.,1.])
        placed_rotation=rotation if side==1 else mirror@rotation@mirror
        euler=rotation_to_zxy_euler(placed_rotation)
        position=center*np.array([side,1,1])
        side_axis=mirror@axis
        shank_position=position-side_axis*.59
        for stock_id,place,scale in [(893,shank_position,.90),(894,position,.78)]:
            part=ET.Element('part',id=str(stock_id),instanceId=str(next_id),ignorePhysics='true')
            ET.SubElement(part,'position',**{a:fmt(place[i]) for i,a in enumerate('xyz')})
            ET.SubElement(part,'rotation',**{a:fmt(euler[i]) for i,a in enumerate('xyz')})
            ET.SubElement(part,'scale',x=fmt(scale*side),y=fmt(scale),z=fmt(scale))
            ET.SubElement(part,'color',hex=ANCHOR,gloss='0')
            ET.SubElement(part,'armor',value='5')
            output.append(part);next_id+=1
    return output,next_id


def rotation_to_zxy_euler(matrix):
    matrix=np.asarray(matrix,dtype=float)
    x=math.asin(float(np.clip(-matrix[1,2],-1,1)))
    cx=math.cos(x)
    if abs(cx)>1e-8:
        y=math.atan2(matrix[0,2],matrix[2,2])
        z=math.atan2(matrix[1,0],matrix[1,1])
    else:
        y=math.atan2(-matrix[2,0],matrix[0,0]);z=0.
    return np.degrees([x,y,z])


def build():
    root=ET.parse(INPUT).getroot();ship=root.find('ship')
    parts={int(p.get('instanceId')):p for p in ship.findall('part')}
    reference={int(p.get('instanceId')):p for p in ET.parse(REFERENCE).findall('./ship/part')}
    groups=part_groups(ship)
    marker_ids=[]
    blue_ids=[]
    marked_colors={}
    for i,part in parts.items():
        color=part.find('color').get('hex','').upper()
        if color in MARKS:
            marker_ids.append(i)
            marked_colors[i]=color
            if color=='0000FF' and part.get('id')=='701':
                blue_ids.append(i)
            if i in reference:
                part.find('color').set('hex',reference[i].find('color').get('hex'))
    remove_ids={int(i) for i in groups['Bow Hull'].get('ids','').split(',') if i}
    remove_ids.update(int(i) for i in groups['Anchor Recesses'].get('ids','').split(',') if i)
    remove_ids.update(int(i) for i in groups['Bow Anchors'].get('ids','').split(',') if i)
    stern_remove=[]
    for i in groups['Stern Hull'].get('ids','').split(','):
        if not i:continue
        instance_id=int(i);part=parts[instance_id]
        if part.get('id') not in ('0','701'):continue
        v=read_world_points(part)
        if v[:,2].min()<-55.49:
            stern_remove.append(instance_id)
    remove_ids.update(stern_remove)
    green_ids={1045,1046,1047,1048,1051,1052,1563,1564,1565,1566,1567}
    remove_ids.update(green_ids)
    deck_group_ids=set(groups['Deck'].get('ids','').split(','))
    remove_ids.update(i for i in marker_ids if str(i) in deck_group_ids and
                      marked_colors[i] in ('FF0000','FFFF00'))
    remove_ids.update(blue_ids)
    remove_parts(ship,remove_ids)
    ids={int(p.get('instanceId')):p for p in ship.findall('part')}
    next_id=max(ids)+1
    next_id,blue_added,blue_source=split_blue_segments(ship,parts,blue_ids,next_id)

    belt=next(p for p in ship.findall('part') if int(p.get('instanceId'))==120)
    set_belt_top_to_deck(belt)
    next_id,green_removed,green_added=add_green_transition(ship,next_id)

    cap_stations=np.round(np.arange(-67.32,-64.24,.15),5).tolist()+[-64.24]
    aft_stations=cap_stations+[
                  -63.5,-62.6,-61.5,-60.2,-58.9,-57.7,-56.5,-55.5]
    fore_stations=[56.7,57.4,58.2,59.,60.,61.,62.,63.,64.,65.,66.,67.,68.,68.3]
    stern_part=make_freeform([aft_ring(z) for z in aft_stations],next_id,HULL)
    add_group_part(ship,stern_part,'Stern Hull');stern_id=next_id;next_id+=1
    bow_part=make_freeform([fore_ring(z) for z in fore_stations],next_id,HULL)
    add_group_part(ship,bow_part,'Bow Hull');bow_id=next_id;next_id+=1
    anchor_parts,next_id=source_anchor_parts(next_id)
    for part in anchor_parts:
        add_group_part(ship,part,'Bow Anchors')

    ship.set('description','Grozovoi V3 | Lofted bow and stern, full 3D stock anchors, doubled marked sections')
    ship.set('alwaysgeneratenewthumbnail','True')
    ET.indent(root,space='  ')
    ET.ElementTree(root).write(MODEL,encoding='utf-8',xml_declaration=True)
    report={'input_sha256':digest(INPUT),'output_sha256':digest(MODEL),'reference_v2_sha256':digest(REFERENCE),
            'source_obj_sha256':digest(Path(r'E:\海军素材\模型\雷暴 (2)\雷暴.obj')),
            'removed_ids':sorted(remove_ids),'removed_stern_ids':stern_remove,
            'blue_source_ids':blue_source,'blue_added_ids':blue_added,'blue_segment_count':len(blue_source)*2,
            'green_removed_ids':sorted(green_removed),'green_added_ids':green_added,
            'bow_1669':bow_id,'stern_1669':stern_id,'1669_ids':[2716,2723,stern_id,bow_id],
            'anchor_parts':len(anchor_parts),
            'total_parts':len(ship.findall('part')),'source_transform':'OBJ x15, same origin, +Z forward'}
    (D/'build_v3.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    build()
