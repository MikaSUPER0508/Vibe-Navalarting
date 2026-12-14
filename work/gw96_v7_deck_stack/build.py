import hashlib
import json

from bow import D, ET, build_bow, build_lower, evaluated_meshes, native, np, read, color
from deck import WOOD, cap_triangles, main_deck, narrow_edges, quarterdeck, span_stacks, vertex_part

NAME = 'GW96_Hull_V7_Deck_Stack'
MODEL = D/(NAME+'.na')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build():
    root,parts,g = read(D/'input.na')
    upper,remove_upper,right = build_bow(parts,g,max(parts)+1)
    lower,remove_lower,_ = build_lower(parts,g,max(parts)+2)
    bow_parts = {int(part.get('instanceId')):part for part in (upper,lower)}
    stage = {int(part.get('instanceId')):part for part in ET.parse(D/'bow.na').findall('./ship/part')}
    assert all(ET.tostring(bow_parts[i])==ET.tostring(stage[i]) for i in stage)
    meshes = evaluated_meshes(D/'bow.mesh',bow_parts)
    upper_v,upper_f,_ = meshes[max(parts)+1]
    bow_roof = cap_triangles(upper_v[upper_f],.85)

    replacements = {}
    stacks,edges,shoulders = span_stacks(g)
    steel_deleted = set()
    steel_regions = []
    for members,new in stacks:
        steel_deleted.add(members[-1])
        replacements.update({i:vertex_part(parts[i],i,q) for i,q in new.items()})
        steel_regions.extend(new.values())
    steel_roof = cap_triangles(np.array(steel_regions)[:,native.F].reshape(-1,3,3))
    steel_roof = steel_roof[steel_roof[:,:,1].min(1)>7.75]
    main_ids = [i for i,v in g.items() if color(parts[i])==WOOD and v[:,2].min()>=-60.-1e-6]
    wood,edges,thickness = main_deck(range(2847,2851),g,edges,shoulders,steel_roof,bow_roof,right)
    print('Main deck',len(main_ids),'->',len(wood),'panels; thickness',thickness,'m',flush=True)

    aft_support = np.array([v for i,v in g.items() if color(parts[i])=='65727B' and
                            v[:,2].min()<-67.54 and v[:,2].max()>-73.71])
    aft_sky = cap_triangles(aft_support[:,native.F].reshape(-1,3,3),.75)
    aft_roof = aft_sky[(aft_sky[:,:,1].min(1)>=4.94)&(aft_sky[:,:,1].max(1)<5.90)]
    aft_deck = quarterdeck(g,aft_roof,aft_sky)
    print('Quarterdeck forward nodes',[(i,v[:2,1].round(5).tolist()) for i,v in aft_deck.items()],flush=True)
    for i,q in aft_deck.items():
        replacements[i] = vertex_part(parts[i],i,q)
        replacements[i].set('ignorePhysics','true')

    # The aft boards are cosmetic skins as well. Leave their original geometry.
    for i in set(range(2827,2878))-set(aft_deck):
        replacements[i] = deepcopy_part = ET.fromstring(ET.tostring(parts[i]))
        deepcopy_part.set('ignorePhysics','true')

    trim = narrow_edges(edges)
    next_id = max(bow_parts)+1
    wood_pieces = {}
    for j,q in enumerate(wood):
        i = main_ids[j] if j<len(main_ids) else next_id
        if j>=len(main_ids):
            next_id+=1
        p = vertex_part(parts[main_ids[0]],i,q)
        p.set('ignorePhysics','true')
        wood_pieces[i] = p
        if i in parts:
            replacements[i] = p
    trim_pieces = {}
    for q in trim:
        p = vertex_part(parts[1106],next_id,q)
        p.set('ignorePhysics','true')
        trim_pieces[next_id] = p
        next_id+=1

    removed = remove_upper|remove_lower|steel_deleted|(set(main_ids)-wood_pieces.keys())
    added = bow_parts | {i:v for i,v in wood_pieces.items() if i not in parts} | trim_pieces
    ship = root.find('ship')
    for i,p in parts.items():
        if i in removed:
            ship.remove(p)
        elif i in replacements:
            at = list(ship).index(p)
            ship.remove(p)
            ship.insert(at,replacements[i])
    group_node = ship.find('partGroups')
    for p in added.values():
        ship.insert(list(ship).index(group_node),p)
    new_groups = { 'Underwater hull':[max(parts)+2], 'Topsides':[max(parts)+1],
                   'Deck':[i for i in added if i in wood_pieces or i in trim_pieces] }
    for group in group_node:
        indices = [int(i) for i in group.get('ids').split(',') if int(i) not in removed]
        indices.extend(new_groups.get(group.get('name'),[]))
        group.set('ids',','.join(map(str,indices)))
        if int(group.get('primary')) not in indices:
            group.set('primary',str(indices[0]))
    ship.set('description','GW96 | Layered deck and continuous spline bow')
    ET.indent(root)
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    values = dict(input_sha256=sha(D/'input.na'),reference_sha256=sha(D/'demo.na'),candidate_sha256=sha(MODEL),
                  parts=len(parts)-len(removed)+len(added),removed=sorted(removed),added=sorted(added),
                  replaced=sorted(replacements),topsides_removed=sorted(remove_upper),underwater_removed=sorted(remove_lower),
                  bow_instances=list(bow_parts),midbody_stacks=[list(new) for _,new in stacks],
                  main_deck=list(wood_pieces),rim=list(trim_pieces),quarterdeck=list(aft_deck),
                  main_deck_thickness_m=thickness)
    (D/'Build.json').write_text(json.dumps(values,indent=2),encoding='utf-8')
    print('Parts:',values['parts'], 'removed:',len(removed),'added:',len(added),flush=True)


if __name__=='__main__':
    build()
