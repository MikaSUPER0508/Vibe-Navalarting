import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v7'))
from build_v7 import Ship,digest,mesh,read,triangles_for,unity_vertices
from build_v4 import Source
from check_v2 import F,check_hexes,volume
from details import Surface
from core import world
from shape import PAINT,compact,normalize_vanes,redraw_shell,regroup,reseat
from physics import advanced,hydro,install_systems,rated,speed

BASE=HERE/'Input_955A_V7.na'


def measure_datum(parts,groups):
    tri=np.array([mesh(parts[i])[0] for i in groups['White waterline']])
    return float(np.median(tri[:,:,1]))


def geometric_proof(parts,pairs,moved,stock_frames,hull):
    v={i:unity_vertices(p) for i,p in parts.items() if p.get('id')=='701'}
    values=np.asarray(list(v.values()))
    front=values[:,F[:2]]
    normal=np.cross(front[:,:,1]-front[:,:,0],front[:,:,2]-front[:,:,0])[:,:,2]
    advance=values[:,:4,2].mean(1)-values[:,4:,2].mean(1)
    jac=check_hexes(values)
    fail=[(i,float(a),float(n.min()),float(j)) for i,a,n,j in zip(v,advance,normal,jac)
          if a<=0 or n.min()<=0 or j<=0]
    assert not fail,fail[:18]
    assert all(volume(block,F)>1e-10 for block in values)
    gap=[]
    for i in moved:
        nodes=v[i][abs(v[i][:,2]-59.58)<.00003]
        for key,_ in pairs:
            a,b=v[key][4:],v[key][:4]
            t=(nodes[:,2,None]-a[None,:,2])/(b[None,:,2]-a[None,:,2])
            approx=a[None,:,:]+t[:,:,None]*(b-a)[None,:,:]
            err=np.linalg.norm(nodes[:,None,:]-approx,axis=2).min(1)
            if np.count_nonzero(err<.001)==2:
                gap.extend(err[err<.001])
                break
        else:
            raise ValueError(f'Unmatched seam at #{i}')
    frames={}
    stock=np.load(HERE.parent/'955A_v6'/'Coamings.npz')
    for item in stock_frames.values():
        i=item['instance']
        raw=stock[parts[i].get('id')+'_v']
        pts=world(parts[i],raw)
        side=np.sign(pts[:,0].mean())
        skin=Surface(hull,0,side)
        def offset(vv):
            return np.asarray([side*x-skin.outward(z,y) for x,y,z in vv])
        foot=offset(pts[raw[:,1]<.01])
        rim=offset(pts[raw[:,1]>.99])
        assert foot.max()<0 and rim.min()>0
        frames[i]={'minimum_seating_mm':1000*float(-foot.max()),
                   'radial_rim_mm':[1000*float(min(rim)),1000*float(max(rim))]}
    return {'checked_701':len(v),'red_transition_seam_max_mm':1000*max(gap),
            'reseated_frames':frames}


def systems_inside(parts,ids,hull):
    # Conservative world-space envelopes using the scaled stock footprints.
    extents={'101':np.array([3,3,6])*.55,'106':np.array([2,2,2])*.18}
    left,right=Surface(hull,0,-1),Surface(hull,0,1)
    clear=[]
    from itertools import product
    for i in ids:
        p=parts[i]
        center=np.array([float(p.find('position').get(a)) for a in 'xyz'])
        delta=extents.get(p.get('id'),np.array([1.4,.85,1.5]))
        if p.get('id')=='1629':
            delta=np.array([float(p.find('scale').get(a)) for a in 'xyz'])*1.5
        for sign in product((-1,1),repeat=3):
            x,y,z=center+delta*np.array(sign)
            clearance=(right.outward(z,y)-x if x>=0 else left.outward(z,y)+x)
            clear.append(float(clearance))
    assert min(clear)>0,min(clear)
    return float(min(clear))


def run():
    baseline=advanced(BASE)
    grouped=HERE/'Grouped_955A_V7.na'
    regroup(BASE,HERE.parent/'955A_v7'/'955A_V7.na',grouped)
    ship=Ship(grouped,excluded=set(),description='955A V8 | submerged 29 kn')
    parts={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    initial,_=read(BASE)
    ref=Path(json.loads((HERE.parent/'955A_v6'/'Build.json').read_text('utf-8'))['reference'])
    src=Source(ref)
    red,pairs,neighbors=redraw_shell(ship,parts)
    normalize_vanes(ship,parts)
    hull=triangles_for(ship,'Main hull','Round hull')
    merges=compact(ship,parts,hull)
    rings=reseat(ship,src,hull,parts,np.load(HERE.parent/'955A_v6'/'Coamings.npz'))
    datum=measure_datum(parts,ship.groups)
    surfaces=triangles_for(ship,'Main hull','Round hull','Stern planes','Vertical rudders',
                           'Forward dive planes','Stern tips','Pump guide vanes')
    s=parts[ship.groups['Sail'][0]]
    bound=np.array([baseline['Min'],baseline['Max']]).reshape(1,2,3)
    sail_minmax=world(s,bound)
    geometry=np.r_[surfaces.reshape(-1,3),sail_minmax.reshape(-1,3)]
    flow=install_systems(ship,parts,datum,geometry,baseline)
    candidate=HERE/'955A_V8.na'
    ship.write(candidate,limit=3200)
    saved,g=read(candidate)
    assert len(saved)<=3200 and sorted(sum(g.values(),[]))==sorted(saved)
    assert [ET.tostring(saved[i].find('position')) for i in g['Propulsion']]==[
        ET.tostring(initial[i].find('position')) for i in g['Propulsion']]
    assert set(int(p.find('armor').get('value')) for p in saved.values())=={flow['armor_mm']}
    assert all(saved[i].find('engine').get('generateSmoke')=='False' for i in flow['engines'])
    for group in PAINT:
        assert all(saved[i].get('ignorePhysics')=='true' for i in g[group])
    integration=advanced(candidate)
    assert abs(integration['AverageThicknessMillimetres']-flow['armor_mm'])<.001
    ht=hydro(saved,flow['armor_mm'],integration,datum)
    ht['error_from_white_mm']=1000*(ht['waterline_y_m']-datum)
    assert abs(ht['error_from_white_mm'])<2.5,ht
    assert ht['reserve_t']>0
    power=rated(flow['engine_types'],ht['mass_t'])
    knots=speed(flow['engine_types'],ht['mass_t'],flow['drag'],flow['fit_length'])
    assert abs(knots-29)<.12,knots
    tank_cent=np.mean([[float(saved[i].find('position').get(a)) for a in 'xyz']
                       for i in flow['tanks']],axis=0)
    total=np.asarray(ht['center_volume'])*ht['volume_m3']
    sub_force_center=(total-ht['reserve_t']*tank_cent)/ht['mass_t']
    assert abs(sub_force_center[2]-ht['center_mass'][2])<.005
    geo=geometric_proof(saved,pairs,neighbors,rings,hull)
    fittings=sensitivity(hull,g,saved)
    flow['minimum_system_clearance_m']=systems_inside(saved,flow['tanks']+flow['fins']+
                                                       flow['engines']+[flow['trim']],hull)
    out={'candidate_sha256':digest(candidate),'baseline_sha256':digest(BASE),
         'parts_before':len(initial),'parts':len(saved),'red_marked':red,
         'red_merged_pairs':pairs,'red_neighbor_updates':neighbors,'fragment_merges':merges,
         'geometry':geo,'nearby_decorations':fittings,'physics':flow,'advanced_sail':integration,
         'hydrostatic':ht,'estimated_knots':knots,'effective_hp':power,
         'ballast_center':tank_cent.tolist(),'submerged_force_center':sub_force_center.tolist(),
         'source_reference':str(ref),'game_runtime_test':False}
    (HERE/'Verification.json').write_text(json.dumps(out,indent=2),'utf-8')
    print(json.dumps(out,indent=2))


def sensitivity(hull,groups,parts):
    checks=0
    envelope={s:Surface(hull,0,s) for s in (-1,1)}
    for group in ('White waterline','Walkway borders','Walkway diagonals'):
        for i in groups[group]:
            v,_=mesh(parts[i])
            if not (58.5<v[:,2].max() and v[:,2].min()<60.3):
                continue
            skin=envelope[np.sign(v[:,0].mean())]
            limits=[skin.sign*x-skin.outward(z,y) for x,y,z in v]
            assert min(limits)<0<max(limits),(i,limits)
            checks+=1
    return {'parts_checked_near_reworked_hull':checks}


if __name__=='__main__':
    run()
