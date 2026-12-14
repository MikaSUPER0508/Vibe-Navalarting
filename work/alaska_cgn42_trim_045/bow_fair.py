"""Fair the existing after ends of the Alaska forecastle bulwarks."""
from copy import deepcopy
from pathlib import Path
import sys

import numpy as np

SKILL = Path.home()/'.codex/skills/navalart-native-shipwright/scripts'
sys.path.insert(0,str(SKILL))
import native_geometry as native

PANEL_IDS = {1: [1389,*range(1455,1464)], -1: [1370,*range(1446,1455)]}
BASIS = {1: (1390,1409,1411,1944), -1: (1371,1408,1410,1929)}
SECTIONS = np.array([65.30, 65.53, 65.78, 66.19, 66.67, 67.15, 67.62, 68.09, 68.55, 68.975])
PORT_ORDER = [1,0,3,2]


def hermite(u, end, last_slope, start=0):
    """Blend from a horizontal tangent to a measured end value and slope."""
    return start + u*u*((end-start)*(3-2*u) + (u-1)*last_slope)


def world(parts, i):
    return native.mesh(parts[i])[0]


def section_curve(parts, side):
    anchor, skirt, next_skirt, _ = BASIS[side]
    order = [0,1,2,3] if side == 1 else PORT_ORDER
    reflect = np.array([side,1,1])
    next_panel = world(parts, anchor).reshape(2,4,3)[:,order]*reflect
    next_root = world(parts, next_skirt).reshape(2,4,3)[:,order]*reflect
    old_root = world(parts, skirt).reshape(2,4,3)[:,order]*reflect
    old_deck = world(parts,924)[[0,4]]
    aft = old_deck[1]
    shoulder = (old_root[1,0]+old_deck[0])*.5
    front = (old_root[0,0]+next_panel[1,2]+next_root[1,0])/3
    front_inner = (old_root[0,1]+next_panel[1,3]+next_root[1,1])/3
    stations = np.stack([aft, shoulder, front])
    base = np.column_stack([np.interp(SECTIONS,stations[:,2],stations[:,axis]) for axis in (0,1)] + [SECTIONS])
    duration = SECTIONS[-1]-SECTIONS[0]
    u = (SECTIONS-SECTIONS[0])/duration
    end_flare = next_panel[1,0]-next_panel[1,2]
    forward_flare = next_panel[0,0]-next_panel[0,2]
    last_slope = (forward_flare-end_flare)/(next_panel[0,0,2]-next_panel[1,0,2])*duration
    flare_x = hermite(u,end_flare[0],last_slope[0])
    flare_y = hermite(u,end_flare[1],last_slope[1],start=.006)
    # The aft cap ends six millimetres above the deck. Its foot stays on the
    # same exterior edge. The wall widens only as the shoulder rises.
    base_width = hermite(u,float(front[0]-front_inner[0]),0.,start=.038)
    top_width = hermite(u,float(next_panel[1,0,0]-next_panel[1,1,0]),0.,start=.038)
    foot_outer = base.copy()
    foot_inner = base-np.column_stack([base_width,np.zeros((len(u),2))])
    crest_outer = base+np.column_stack([flare_x,flare_y,np.zeros(len(u))])
    crest_inner = crest_outer-np.column_stack([top_width,np.zeros((len(u),2))])
    panels = np.stack([crest_outer,crest_inner,foot_outer,foot_inner],axis=1)
    panels[-1] = next_panel[1].copy()
    panels[-1,[2,3]] = np.stack([front,front_inner])
    # The first two wall cells rest directly on the uncut aft deck.
    # Starting at its forward seam, replace the old 50 mm edge strip.
    low_outer = foot_outer-np.array([0.,.05,0.])
    lo_samples = np.stack([old_root[1,2],next_root[1,2]])
    low_outer[2:,0] = np.interp(SECTIONS[2:],lo_samples[:,2],lo_samples[:,0])
    # Main deck 945 is trimmed inboard. Match its original straight side,
    # filling the section to this plane throughout the ramp.
    cut_inner = world(parts,945)[[4,0]]
    skirt_inner = np.interp(SECTIONS,cut_inner[:,2],cut_inner[:,0])
    upper_inner = base.copy()
    upper_inner[:,0] = skirt_inner
    lower_inner = upper_inner-np.array([0.,.05,0.])
    skirts = np.stack([foot_outer,upper_inner,low_outer,lower_inner],axis=1)
    skirts[2] = old_root[1]
    skirts[-1] = next_root[1]
    skirts[-1,:2] = panels[-1,2:]
    seam_original = np.linalg.norm(panels[-1]-next_panel[1],axis=1).max()
    assert seam_original < .001, seam_original
    return panels, skirts


def vertex_piece(i, template, vertices):
    made = native.make_vertex_hull(i,vertices,armor=32,decimals=9)
    for tag in ('vertexData','position','rotation','scale','color','armor'):
        assert template.find(tag) is not None
    result = deepcopy(template)
    result.set('instanceId',str(i))
    for tag in ('vertexData','position','rotation','scale'):
        result.find(tag).attrib.update(made.find(tag).attrib)
    return result


def corner_check(p):
    v,f = native.mesh(p)
    t = v[f]
    normals = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    assert (normals[:2,2]>0).all() and v[:4,2].mean()>v[4:,2].mean()
    assert np.linalg.norm(normals,axis=1).min()>1e-7
    assert native.volume(v,f)>1e-6
    return v


def hull_side_intersection(crest, z):
    return np.array([[np.interp(z,SECTIONS,crest[:,j,k]) for k in range(3)] for j in range(4)])


def transition_bends(points):
    segments = np.diff(points,axis=0)
    tangent = segments / np.linalg.norm(segments,axis=1)[:,None]
    cosine = (tangent[1:]*tangent[:-1]).sum(axis=1)
    return np.degrees(np.arccos(np.clip(cosine,-1.,1.)))


def check_contacts(parts, side, result):
    """Measure the refitted bracket and deck contact from final native triangles."""
    outer = 0 if side==1 else 1
    reflect = np.array([side,1,1])
    bracket = world(parts,result['brace'])*reflect
    t = np.concatenate([world(parts,i)[native.F] for i in result['wall_ids']])*reflect
    seating = []
    for x,y,z in np.linspace(bracket[outer],bracket[outer+4],13):
        hits = native.ray_hits([x-1.,y,z],[1.,0.,0.],t)-1.
        assert len(hits)==2
        seating.append(min(-hits[0],hits[1]))
    assert min(seating)>.015
    deck_reference = world(parts,924)[[4,0]]
    ramp = np.vstack([world(parts,i)[[outer+2,outer+6]]*reflect for i in result['wall_ids'][:2]])
    matched = np.column_stack([np.interp(ramp[:,2],deck_reference[:,2],deck_reference[:,a]) for a in (0,1)])
    deck_seam = float(np.linalg.norm(matched-ramp[:,:2],axis=1).max())
    assert deck_seam<.001
    return dict(min_brace_seating_m=float(min(seating)),max_deck_foot_deviation_m=deck_seam)


def fair_bow(ship, parts):
    """Fair both aft bulwark shoulders and refit their existing first brackets."""
    group = next(g for g in ship.iter('group') if g.get('name')=='Bow bulwark')
    members = [int(i) for i in group.get('ids').split(',')]
    replacements, added, removed, max_seams, sides = {}, {}, set(), [], {}
    next_id = 5500
    for side in (-1,1):
        anchor, root, next_root, brace = BASIS[side]
        panels, skirts = section_curve(parts,side)
        reflect = np.array([side,1,1])
        order = [0,1,2,3] if side == 1 else PORT_ORDER
        reuse = PANEL_IDS[side][0]
        removed.update(PANEL_IDS[side][1:])
        outer = order[0]
        old_end = PANEL_IDS[side][1:6]
        legacy = [
            world(parts,old_end[0])[outer+6],
            *[world(parts,i)[outer+4] for i in old_end],
            world(parts,old_end[-1])[outer],
            world(parts,reuse)[outer],
            world(parts,anchor)[outer],
        ]
        series = {}
        for label, sections, start, old_i in (('wall',panels,0,reuse),('root',skirts,2,root)):
            template = parts[old_i]
            result = []
            for j in range(start,len(SECTIONS)-1):
                is_last = j == len(SECTIONS)-2
                i = old_i if is_last else next_id
                if not is_last:
                    assert i not in parts
                    next_id += 1
                v = np.concatenate([sections[j+1,order],sections[j,order]])*reflect
                p = vertex_piece(i,template,v)
                (replacements if is_last else added)[i] = p
                result.append((i,corner_check(p)))
            for (_, aft),(_, fore) in zip(result,result[1:]):
                max_seams.append(float(np.linalg.norm(aft[:4]-fore[4:],axis=1).max()))
            adj = anchor if label=='wall' else next_root
            max_seams.append(float(np.linalg.norm(result[-1][1][:4]-world(parts,adj)[4:],axis=1).max()))
            series[label] = result
        for j,(_, v) in enumerate(series['root']):
            # At the ramp foot the outer corresponding vertices coincide. The
            # inset at the deck-side foot grants the skirt a hidden overlap.
            top = series['wall'][j+2][1]
            edge = np.array([0,4]) if side==1 else np.array([1,5])
            max_seams.append(float(np.linalg.norm(v[edge]-top[edge+2],axis=1).max()))
        # The first bracket used to meet the larger, steeper shoulder. Retain
        # its lower three edges, and refit the outer upper corners to the wall.
        bracket = world(parts,brace)
        for j in ([0,4] if side==1 else [1,5]):
            z = bracket[j,2]
            upper_out,upper_in,lower_out,lower_in = hull_side_intersection(panels,z)
            t = .79
            target = lower_in+t*(upper_in-lower_in)
            target[0] += .022
            bracket[j] = target*reflect
        p = vertex_piece(brace,parts[brace],bracket)
        corner_check(p)
        replacements[brace] = p
        crest = np.vstack([panels[:,0]*reflect,world(parts,anchor)[outer]])
        sides[str(side)] = {
            'wall_ids':[i for i,_ in series['wall']],
            'root_ids':[i for i,_ in series['root']],
            'brace':brace,
            'former_crest_arc_deg_max':float(transition_bends(legacy).max()),
            'crest_arc_deg_max':float(transition_bends(crest).max()),
            'foot_z_limits_m':SECTIONS[[0,-1]].tolist(),
            'aft_crest_rise_m':float(panels[0,0,1]-panels[0,2,1]),
        }
    assert max(max_seams)<.001, max(max_seams)
    positions = {int(p.get('instanceId')):j for j,p in enumerate(ship) if p.tag=='part'}
    for i in sorted(replacements,key=positions.get,reverse=True):
        ship.remove(parts[i])
        ship.insert(positions[i],replacements[i])
        parts[i] = replacements[i]
    for i in sorted(removed):
        ship.remove(parts.pop(i))
    insertion = next((j for j,p in enumerate(ship) if p.tag!='part'),len(ship))
    for j,(i,p) in enumerate(added.items(),insertion):
        ship.insert(j,p)
        parts[i] = p
    assert all(not (set(map(int,g.get('ids').split(',')))&removed) for g in ship.iter('group') if g is not group)
    group.set('ids',','.join(map(str,[i for i in members if i not in removed]+list(added))))
    for side,data in sides.items():
        data.update(check_contacts(parts,int(side),data))
    return dict(changed=sorted(replacements),added=sorted(added),removed=sorted(removed),
                max_shared_seam_m=max(max_seams),sides=sides)


if __name__=='__main__':
    import xml.etree.ElementTree as ET
    import json
    from pathlib import Path

    directory = Path(__file__).resolve().parent
    source = ET.parse(directory/'input.na')
    vessel = source.find('ship')
    current = {int(p.get('instanceId')):p for p in vessel.findall('part')}
    result = fair_bow(vessel,current)
    path = directory/'bow_candidate.na'
    ET.indent(source)
    source.write(path,encoding='utf-8',xml_declaration=True)
    reloaded = {int(p.get('instanceId')):p for p in ET.parse(path).findall('ship/part')}
    for i in result['changed']+result['added']:
        corner_check(reloaded[i])
    for side,data in result['sides'].items():
        data.update(check_contacts(reloaded,int(side),data))
    (directory/'Bow.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result))
