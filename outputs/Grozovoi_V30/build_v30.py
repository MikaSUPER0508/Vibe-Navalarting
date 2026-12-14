from pathlib import Path
import sys

D = Path(__file__).resolve().parent
V29 = D.parent / 'Grozovoi_V29'
sys.path.insert(0, str(V29))
from build_v29 import N, R, S, V, MAIN, ET, json, np, element, plan_run, read_prefabs
from build_v27 import mesh_obj
from rails_v28 import exterior

BASE = D / 'input_live_V29.na'
MODEL = D / 'Grozovoi_V30.na'
LIVE = Path.home() / 'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/Grozovoi_V29.na'
DESCRIPTION = 'Grozovoi V30 | Continuous stock rails and stock bollards'
FORE_SPAN = [26.09, 66.63]
CLOSED_OPENINGS = [[51.68, 53.30], [57.17, 58.91]]
HULL_FITTINGS = 'Hull Fittings'
BOLLARD = '172'


def previous_build():
    return json.loads((V29 / 'Build.json').read_text('utf-8'))


def native_meshes():
    meshes = read_prefabs()
    with np.load(D / 'Bollard_Meshes.npz') as stock:
        meshes[BOLLARD] = stock['v'+BOLLARD], stock['f'+BOLLARD]
    return meshes


def fore_candidate(run):
    return run['support'] == MAIN and run['span'][0] >= FORE_SPAN[0]


def center(nodes):
    return (nodes.min(axis=0) + nodes.max(axis=0)) / 2


def matrix(angles):
    return N.rotation(ET.Element('rotation', **dict(zip('xyz',map(str,angles)))))


def deck_heights(deck, xz):
    return exterior(xz,deck,1.)


def stock_bollard(source, record, tri, run, verts, paint):
    obj = mesh_obj(source).reshape(-1,3)
    caps = obj[obj[:,1] > obj[:,1].max()-.13]
    aft = center(caps[caps[:,2] < center(obj)[2]])
    forward = center(caps[caps[:,2] > center(obj)[2]])
    delta = forward-aft
    yaw = np.degrees(np.arctan2(delta[0],delta[2]))
    flat = matrix([0,yaw,0])
    scale = np.ptp(obj@flat,axis=0) / np.ptp(verts,axis=0)
    mesh = verts*scale
    foot = np.abs(mesh[:,1]-mesh[:,1].min()) < .0001
    x,y,z = record['station']
    side = run['side']
    route = np.array(run['nodes'])
    deck = tri[:,:,[1,0,2]]
    model = mesh@flat.T
    xz = model[:,[0,2]]+[x,z]
    clearance = (np.interp(xz[:,1],route[:,2],route[:,0])-xz[:,0])*side
    inside = max(.0,.069-float(clearance.min()))
    x -= side*inside
    xy = model[foot][:,[0,2]]+[x,z]
    dz = deck_heights(deck,xy)
    assert np.isfinite(dz).all()
    # Match the mean local deck slope, then bury the entire bearing face.
    basis = np.c_[mesh[foot][:,[0,2]],np.ones(np.count_nonzero(foot))]
    gx,gz,_ = np.linalg.lstsq(basis,dz,rcond=None)[0]
    angles = [np.degrees(-np.arctan(gz)),yaw,np.degrees(np.arctan(gx))]
    model = mesh@matrix(angles).T
    xy = model[foot][:,[0,2]]+[x,z]
    dz = deck_heights(deck,xy)
    y = float(np.min(dz-model[foot,1])-.011)
    assert np.isfinite(y)
    p = ET.Element('part',id=BOLLARD,instanceId='0',ignorePhysics='true')
    for name,vec in [('position',[x,y,z]),('rotation',angles),('scale',scale)]:
        ET.SubElement(p,name,**dict(zip('xyz',(N.fmt(v,8) for v in vec))))
    ET.SubElement(p,'color',hex=paint)
    ET.SubElement(p,'armor',value='5')
    return p, {'source':source,'replaces':record['parts'],'inboard_shift_m':inside,
               'original_station':record['station'],'mesh_scale':scale.tolist()}


def build():
    _, parts, groups = R.read(BASE)
    previous = previous_build()
    assert S.digest(BASE) == previous['sha256']
    fore = [r for r in previous['rails'] if fore_candidate(r)]
    keep = [r for r in previous['rails'] if not fore_candidate(r)]
    old_rails = {i for r in fore for i in r['ids']}
    assert len(fore) == 6 and len(old_rails) == 24
    assert old_rails <= set(groups[MAIN])
    color, = {parts[i].find('color').get('hex') for i in old_rails}
    gear = json.loads((D.parent/'Grozovoi_V27'/'Build.json').read_text('utf-8'))['gear']['items']
    bitts = {k:v for k,v in gear.items() if k.startswith('rm281_bollard_')}
    old_bitts = {i for r in bitts.values() for i in r['parts']}
    assert len(bitts)==4 and len(old_bitts)==20 and old_bitts <= set(groups[HULL_FITTINGS])
    floor = V.cat(parts, groups['Deck'])
    S.INPUT, S.OUT, S.MODEL = BASE, D, MODEL
    edit = S.Ship()
    for i in sorted(old_rails):
        edit.remove(i, 'Uninterrupted foredeck railing')
    for i in sorted(old_bitts):
        edit.remove(i, 'Replaced by a stock twin bollard')
    new_runs = {}
    for side in (-1,1):
        formerly = sorted((r for r in fore if r['side'] == side),key=lambda r:r['span'][0])
        assert [[a['span'][1], b['span'][0]] for a,b in zip(formerly,formerly[1:])] == CLOSED_OPENINGS
        run = {'side': side, 'span': FORE_SPAN, 'support': MAIN, 'offset_m': formerly[0]['offset_m']}
        nodes = plan_run(run, floor)
        # Ease the short section straddling the break in foredeck sheer.
        # Adjacent stock rails then meet at the top as well as at their feet.
        index = np.searchsorted(nodes[:,2], [52.95,55.51])
        assert np.all(np.abs(nodes[index,2]-[53.02,55.63])<.18)
        nodes[index,1] += [-.010,.012]
        ids = [edit.place(element(a,b,False,color), MAIN, 'Uninterrupted stock railing')
               for a,b in zip(nodes,nodes[1:])]
        new_runs[side] = run | {'ids': ids,'nodes': nodes.tolist()}
    bollards = []
    verts,_ = native_meshes()[BOLLARD]
    for source, record in bitts.items():
        run = new_runs[int(np.sign(record['station'][0]))]
        paint = parts[record['parts'][1]].find('color').get('hex')
        p, item = stock_bollard(source,record,floor,run,verts,paint)
        item['id'] = edit.place(p,HULL_FITTINGS,'Stock twin bollard')
        print(source,item['id'],round(item['inboard_shift_m'],4),flush=True)
        bollards.append(item)
    for group in edit.ship.findall('./partGroups/group'):
        name = group.get('name')
        if name in (MAIN,HULL_FITTINGS):
            group.set('ids',','.join(map(str,edit.groups[name])))
            assert int(group.get('primary')) in edit.groups[name]
    for i in reversed(list(edit.added)):
        p = edit.parts[i]
        edit.ship.remove(p)
        edit.ship.insert(0,p)
    edit.ship.set('description',DESCRIPTION)
    ET.indent(edit.root,space='  ')
    ET.ElementTree(edit.root).write(MODEL,encoding='utf-8',xml_declaration=True)
    new = list(new_runs.values())
    report = {'input_path': str(LIVE), 'input_sha256': S.digest(BASE),
              'previous_parts': len(parts), 'parts': len(edit.parts),
              'removed': sorted(edit.removed), 'added': sorted(edit.added),
              'rails': keep + new, 'old_foredeck_runs': fore, 'updated_runs': new,
              'bollards': bollards, 'closed_openings_on_both_sides': CLOSED_OPENINGS,
              'sha256': S.digest(MODEL), 'source_obj_sha256': previous['source_obj_sha256'],
              'source_scale': previous['source_scale'],
              'geometry_basis': 'Actual V29 deck, retained screen breaks and OBJ bollard orientation'}
    (D / 'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(len(parts),len(edit.parts),'total rails',sum(len(r['ids']) for r in report['rails']),flush=True)


if __name__=='__main__':
    build()

