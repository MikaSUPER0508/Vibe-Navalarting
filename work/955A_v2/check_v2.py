from collections import Counter,defaultdict
import json
import xml.etree.ElementTree as ET

import numpy as np

from core import F,HERE,REFERENCE,digest,mesh,volume
from geometry import geometry,part_mesh,read
from hybrid import ring_end
from verify import check_hexes,compare_hull

PRE = ('a','b','c','d','i','ii','iii','iv')


def unity_vertices(p):
    assert [float(p.find('rotation').get(ax)) for ax in 'xyz']==[0.,0.,0.]
    assert [float(p.find('scale').get(ax)) for ax in 'xyz']==[1.,1.,1.]
    p0 = np.float32([float(p.find('position').get(ax)) for ax in 'xyz'])
    d = p.find('vertexData')
    loc = np.float32([[float(d.get(k+ax)) for ax in 'xyz'] for k in PRE])
    return (p0+loc).astype(float)


def group_extent(geom, name):
    t = geom[name][0]
    return [t.min((0,1)).tolist(),t.max((0,1)).tolist()]


def shared_701(parts, planned):
    plan = np.load(planned)
    mapping = dict(zip(plan['ids'],plan['vertices']))
    records = defaultdict(list)
    for i,p in parts.items():
        if p.get('id') != '701':
            continue
        v = unity_vertices(p)
        target = mapping.get(i)
        if target is None:
            target,_ = mesh(p)
        assert np.linalg.norm(target-v,axis=1).max() < .001
        for k,s in zip(target,v):
            records[tuple(np.round(k,6))].append(s)
    pairs = [np.array(p) for p in records.values() if len(p)>1]
    error = max(np.linalg.norm(p[:,None]-p[None,:],axis=2).max() for p in pairs)
    assert error<=.001,error
    return len(pairs),float(error*1000)


def ring_join(parts,groups,stations):
    ids = iter(stations['round_ids'])
    num = len(stations['round_ids'])
    max_00 = 0.
    profile = {}
    for z in stations['round']:
        ps = [parts[next(ids)] for _ in z[1:]]
        for left,right,at in zip(ps,ps[1:],z[1:-1]):
            ya,xa = ring_end(left,at)
            yb,xb = ring_end(right,at)
            max_00 = max(max_00,np.linalg.norm(np.c_[ya-yb,xa-xb],axis=1).max())
        profile[z[0]] = ring_end(ps[0],z[0])
        profile[z[-1]] = ring_end(ps[-1],z[-1])
    assert max_00 <= .001,max_00
    h = np.array([unity_vertices(parts[i]) for i in groups['Main hull']]).reshape(-1,3)
    max_701 = 0.
    interfaces = 0
    for z, (y,x) in profile.items():
        q = h[abs(h[:,2]-z)<.00004]
        if not len(q):
            continue
        interfaces += 1
        wx = np.interp(q[:,1],y,x)
        er = np.linalg.norm(np.c_[abs(q[:,0])-wx,q[:,2]-z],axis=1).max()
        max_701 = max(max_701,er)
    assert interfaces == 4 and max_701 <= .001,(interfaces,max_701)
    return {'round_hull_parts':num,'round_to_round_max_mm':float(max_00*1000),
            'round_to_701_max_mm':float(max_701*1000)}


def pump_join(parts,groups,pump,stock):
    shroud = [parts[i] for i in groups['Pump-jet shroud']]
    case = next(p for p in shroud if p.get('id') == '1148' and float(p.find('scale').get('y'))>1.6)
    pipe,_,_ = part_mesh(case,stock)
    panels = np.concatenate([unity_vertices(p) for p in shroud if p.get('id')=='701'])
    maximum = 0.
    for z in pump['tube_range_z_m']:
        a = pipe[abs(pipe[:,2]-z)<1e-5]
        b = panels[abs(panels[:,2]-z)<1e-5]
        distance = np.linalg.norm(a[:,None]-b[None,:],axis=2)
        maximum = max(maximum,distance.min(1).max(),distance.min(0).max())
    assert maximum <= .001,maximum
    center = [0,pump['axis_y_m']]
    pipe_radius = np.linalg.norm(pipe[:,:2]-center,axis=1)
    assert np.isclose(pipe_radius.max(),pump['tube_outer_radius_m'],atol=1e-5)
    return {'stock_ids':Counter(p.get('id') for p in shroud if p.get('id')!='701'),
            'pipe_to_701_max_mm':float(maximum*1000),'outer_diameter_m':float(2*pipe_radius.max()),
            'pipe_bore_diameter_m':float(2*pipe_radius.min())}


def run():
    candidate = HERE/'955A_V2.na'
    build = json.loads((HERE/'Build.json').read_text(encoding='utf8'))
    assert digest(candidate)==build['candidate_sha256']
    assert digest(REFERENCE)==build['reference_sha256']
    parts,groups = read(candidate)
    base,base_groups = read(HERE/'Input_955A_V1.na')
    assert len(parts)<=2800 and len(ET.parse(candidate).findall('./ship/part'))==len(parts)
    assert sorted(sum(groups.values(),[]))==sorted(parts)
    assert set(p.get('id') for p in parts.values())=={'0','701','717','1148'}
    assert all(ET.tostring(parts[i])==ET.tostring(p) for i,p in base.items()
               if i not in build['removed_ids'])
    faces = np.array([unity_vertices(p) for p in parts.values() if p.get('id')=='701'])
    hex_ids = [i for i,p in parts.items() if p.get('id')=='701']
    face = faces[:,F[:2]]
    normal = np.cross(face[:,:,1]-face[:,:,0],face[:,:,2]-face[:,:,0])[:,:,2]
    forward = faces[:,:4,2].mean(1)-faces[:,4:,2].mean(1)
    volumes = [volume(v,F) for v in faces]
    jacobians = check_hexes(faces)
    issues = [(i,float(j),float(w)) for i,j,w in zip(hex_ids,jacobians,volumes)
              if j<=0 or w<=1e-10]
    assert (normal>0).all() and (forward>0).all()
    assert not issues,issues
    round_volumes = [volume(*mesh(p)) for p in parts.values() if p.get('id')=='0']
    assert min(round_volumes)>0
    positions,seam = shared_701(parts,HERE/'Planned701.npz')
    stock=np.load(HERE/'stock.npz')
    for group in ('Deck lines','Draft marks'):
        for i in groups[group]:
            assert parts[i].get('ignorePhysics') == 'true'
    geom=geometry(candidate)
    hull_flanks=np.concatenate([geom[n][0] for n in ('Main hull','Round hull')])
    merged_hull=np.concatenate([hull_flanks,geom['Deck hatches'][0],geom['Bow fairings'][0]])
    report = {
        'before_parts':len(base),
        'parts':len(parts),'part_counts':dict(Counter(p.get('id') for p in parts.values())),
        'group_counts':{n:len(ids) for n,ids in groups.items()},
        'focus_counts':{n:{'v1':sum(len(base_groups[k]) for k in old),
                           'v2':sum(len(groups[k]) for k in new)}
                        for n,old,new in [
                            ('Pressure hull',['Main hull'],['Main hull','Round hull']),
                            ('Sail casing',['Sail'],['Sail']),
                            ('Pump casing and hub',['Stern shroud','Stern hub'],['Pump-jet shroud','Pump-jet hub'])]},
        'candidate_sha256':digest(candidate),'baseline_sha256':build['baseline_sha256'],
        'checked_701':len(faces),'minimum_abcd_forward_m':float(forward.min()),
        'minimum_sampled_hex_jacobian':float(jacobians.min()),
        'minimum_701_volume_m3':float(min(volumes)),
        'minimum_type0_volume_m3':float(min(round_volumes)),
        'shared_701_positions':positions,'shared_701_max_mm':seam,
        'circular_sections':ring_join(parts,groups,build['stations_m']),
        'pump':pump_join(parts,groups,build['pump'],stock),
        'marks':{'ignore_physics_checked':build['paint_pieces'],
                 'deck_lines_bounds_m':group_extent(geom,'Deck lines'),
                 'draft_marks_bounds_m':group_extent(geom,'Draft marks'),
                 'source_components':build['texture_components_placed']},
        'source_surface_comparison':compare_hull(REFERENCE,merged_hull),
        'baseline_source_surface_comparison':json.loads(
            (HERE.parent/'955A/Verification.json').read_text(encoding='utf8'))['hull_source_comparison'],
        'game_runtime_test':False,
    }
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    run()
