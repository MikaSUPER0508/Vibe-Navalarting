"""Build horizontally layered, fully solid bulwarks from the original perimeter."""
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from tune import (SOURCE, LIVE, load, native, np, digest, read_spec, report,
                  remove_auxiliary, apply_tune, set_waterline_datum)
from copy import deepcopy
from stern_name import add_name, verify_name, make_preview
from speed_check import fit_engine, calm_hud_speed
from audit_na import compare_na, signature

OUTPUT = HERE / 'USS CGN-42 Alaska - 20610t Horizontal.na'
BASE = HERE.parent / 'USS CGN-42 Alaska - Trim 20600t.na'


def write_json(name, obj):
    (HERE / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def split_geometry(ship, parts):
    groups = {g.get('name'):g for g in ship.findall('partGroups/group')}
    old = dict(parts)
    changed, added = [], []
    geometry = {i:native.mesh(p)[0] for i,p in old.items() if p.get('id')=='701'}
    indices = {int(p.get('instanceId')):j for j,p in enumerate(ship) if p.tag=='part'}
    next_id = 5600

    def place(template, v, group, reuse):
        nonlocal next_id
        i = template if reuse else next_id
        if not reuse:
            assert i not in parts
            next_id += 1
        # Keep the source plate's local axes. The game accounts a 701's
        # displacement from its local bounding box, including above water.
        p = deepcopy(old[template])
        p.set('instanceId',str(i))
        center=v.mean(0)
        scale=np.array([float(p.find('scale').get(axis)) for axis in 'xyz'])
        local=(v-center)@native.rotation(p.find('rotation'))/scale
        for axis,value in zip('xyz',center):
            p.find('position').set(axis,native.fmt(value,10))
        for key,coords in zip(native.PRE,local):
            for axis,value in zip('xyz',coords):
                p.find('vertexData').set(key+axis,native.fmt(value,10))
        if reuse:
            ship[indices[i]] = p
            changed.append(i)
        else:
            ship.insert(len(parts), p)
            g = groups[group]
            g.set('ids',g.get('ids')+','+str(i))
            added.append(i)
        parts[i] = p
        return i

    # Follow the pre-existing notch at the aft foot. At the lower face of
    # the deck skin the two pieces still use the original topsides edge.
    deck = geometry[924].reshape(2,4,3)
    foot_z = np.mean([geometry[1455][6,2],geometry[1446][7,2]])
    t = (foot_z-deck[1,0,2])/(deck[0,0,2]-deck[1,0,2])
    joint = (1-t)*deck[1]+t*deck[0]
    for side,pid,index in [(0,1455,6),(1,1446,7)]:
        joint[side] = geometry[pid][index]
    deck_new = place(924,np.vstack((joint,deck[1])),'Main deck',False)
    place(924,np.vstack((deck[0],joint)),'Main deck',True)
    sections,tip_interfaces={},{}
    for side in (-1,1):
        swap = [0,1,2,3] if side==1 else [1,0,3,2]
        def mesh(i):
            return geometry[i].reshape(2,4,3)[:,swap].copy()
        def order(fore,aft):
            return np.concatenate((fore[swap],aft[swap]))
        west = 1455 if side==1 else 1446
        main = 1389 if side==1 else 1370
        root = 1409 if side==1 else 1408
        first = list(range(west,west+5))
        second = [west+5,west+6,west+7,west+8,main]
        def shoulder(ids,end):
            panels=[mesh(i)[end] for i in ids]
            return np.array([panels[0][2:],*[wall[:2] for wall in panels]])
        grid = [shoulder(first,1),shoulder(second,1),shoulder(second,0)]
        levels = (grid[2][:,0,1]-grid[2][0,0,1])/(grid[2][-1,0,1]-grid[2][0,0,1])
        for j in range(1,19):
            w = mesh(main+j)[0]
            grid.append(np.array([w[2:]*(1-f)+w[:2]*f for f in levels]))

        rows = []
        for k,rings in enumerate(grid):
            # Insert just two extra horizontal strakes within the first tier.
            # A cubic limited to the lower 36% restores the shell tangent at
            # the wall foot and rejoins the original skin with its old tangent.
            rings = np.array([rings[0],.8*rings[0]+.2*rings[1],.48*rings[0]+.52*rings[1],*rings[1:]])
            if 0<k<len(grid)-1:
                skirt=mesh(root+2*max(0,k-2))[0 if k>=2 else 1]
                if k==1:
                    hull=geometry[944].reshape(2,4,3)[1,swap]
                    tangent=hull[0]-hull[2]
                else:
                    tangent=skirt[0]-skirt[2]
                tangent=tangent/tangent[1]
                wall=(rings[3,0]-rings[0,0])/(rings[3,0,1]-rings[0,0,1])
                height=rings[-1,0,1]-rings[0,0,1]
                for q in rings[1:-1]:
                    dy=q[0,1]-rings[0,0,1]
                    if dy >= .36*height:
                        continue
                    move=(tangent-wall)*dy*(1-dy/(.36*height))**2
                    # The return at the after end and the stem outline are fixed.
                    # Keep the narrow inner surface clear of the centre plane.
                    q[0]+=move
                    q[1]+=move
                    if side*q[1,0]<0:
                        q[1,0]=0.
            rows.append(rings)
        records=[]
        for j,(aft,fore) in enumerate(zip(rows,rows[1:])):
            layer_ids=[]
            for h in range(len(aft)-1):
                if j<2:
                    originals=first if j==0 else second
                    template=originals[max(h-2,0)]
                    reuse=h>=2
                else:
                    template=main+j-1
                    reuse=h==len(aft)-2
                fsection=np.vstack((fore[h+1],fore[h]))
                asection=np.vstack((aft[h+1],aft[h]))
                # Preserve the original closed stem. A centre strip occupies
                # the width between the inner edges of the two terminal walls.
                # Its aft cap forms the original inner face across the opening.
                if j==len(rows)-2:
                    fsection[[1,3],0]=side*.00043
                layer_ids.append(place(template,order(fsection,asection),'Bow bulwark',reuse))
            records.append(layer_ids)
        sections[str(side)] = records
        tip_interfaces[side] = records[-1]
    cap_ids=[]
    for left,right in zip(tip_interfaces[-1],tip_interfaces[1]):
        a,b=native.mesh(parts[left])[0],native.mesh(parts[right])[0]
        vertices=np.stack((b[1],a[0],b[3],a[2],b[5],a[4],b[7],a[6]))
        cap_ids.append(place(1407,vertices,'Bow bulwark',False))
    return dict(changed=sorted(set(changed)),added=added,removed=[],sections=sections,
                stem_fill=cap_ids,split_deck=[deck_new,924])


def build():
    assert digest(LIVE)==digest(SOURCE)=='d28fcd06bd43b11383cb7ad9134f38e66de711a0bc311f39f13dec2c311263e8'
    assert digest(BASE)=='8270a32eb078664b9da33525d27a8199fbb9c8e6d49a0803560a232dfd9878bc'
    tree,ship,parts=load(SOURCE)
    _,_,original=load(SOURCE)
    spec=read_spec()['parts']
    remove_auxiliary(ship,parts)
    bow=split_geometry(ship,parts)
    name=add_name(ship,parts)
    engine=fit_engine(ship,parts,spec)
    trim=apply_tune(ship,parts,spec)
    trim['datum_ids']=set_waterline_datum(parts)
    ship.set('description','USS CGN-42 Alaska | 20610 t | Horizontal bow strakes | ALASKA')
    ET.indent(tree)
    tree.write(OUTPUT,encoding='utf-8',xml_declaration=True)
    _,final,parts=load(OUTPUT)
    bow['sha256']=digest(OUTPUT)
    write_json('Bow.json',bow)
    metrics=report(parts,spec)
    speed=calm_hud_speed(parts,metrics)
    name=verify_name(parts,name)
    make_preview(parts,name,HERE/'Stern.png')
    assert abs(metrics['static_waterline_y_m']-.45)<.001 and 20000<=metrics['mass_t']<=21000
    assert metrics['center_distance_m']<.002 and speed['meets_33_to_35']
    removed={3307,3308,engine['removed_instance']}
    added=set(name['ids']+bow['added'])
    allowed=set(bow['changed']+trim['shell_ids']+trim['house_ids']+trim['frame_ids']+trim['datum_ids']+[engine['replaced_instance']])
    audit=compare_na(SOURCE,OUTPUT,allow_changed=allowed,allow_removed=removed,max_added=len(added),new_decimals=10)
    assert audit['passed'] and set(audit['added_ids'])==added and set(audit['removed_ids'])==removed
    for cls in ('shell','house'):
        for i in trim[cls+'_ids']:
            if i in original:
                assert int(parts[i].find('armor').get('value'))-int(original[i].find('armor').get('value'))==trim[cls+'_addition_mm']
    previous=load(BASE)[2]
    for i in name['ids']+[engine['replaced_instance'],152,153]:
        assert signature(previous[i])==signature(parts[i])
    write_json('Structure.json',audit)
    write_json('Verification.json',dict(sha256=digest(OUTPUT),source_sha256=digest(SOURCE),parts=len(parts),
               after=metrics,speed=speed,stern=name,engine=engine,trim=trim,removed_auxiliary_ids=[3307,3308],runtime_game_loaded=False))
    print(len(parts),metrics,speed['estimated_full_speed_hud_knots'])


if __name__=='__main__':
    build()

