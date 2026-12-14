from collections import Counter
from itertools import combinations_with_replacement
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

from measure_input import HERE,BASE,REF,V10,Source,Ship,digest,grouped,read,triangles_for,half_widths
from aft_sail import evaluate_sail,reform,refit_fittings,reseat_digits
from build_v10 import add_sail_curve,unity_vertices
from check_v2 import F
from core import vector,world,mesh
from details import Surface
from geometry import part_mesh
from physics import CATALOG,POWER,advanced,rated,speed,thrust_needed
from trim import HALF,HOVER,STATIC,capacity,heave,measure,move_axis,set_tank_center,totals,write_vector

OUTPUT=HERE/'VMF Imperator Aleksandr III V11.na'
TANK_SCALE=.85
TARGET_FULL_SPEED=29.16
VERSION10=HERE.parent/'955A_v10'
STOCK=np.load(VERSION10/'Stock.npz')


def displacement_replay(parts,sail,bottom):
    levels,volumes=capacity(parts,sail,bottom)
    mass,vol,mm,vm=totals(parts,sail)
    reserve=vol-mass
    dry=float(np.interp(mass,volumes,levels))
    half=float(np.interp(mass+HALF*reserve,volumes,levels))
    return levels,volumes,mass,vol,dry,half,mm,vm


def correct_trim(parts,sail,tanks,weights,high_ids,low_id,bottom):
    for i in tanks:
        write_vector(parts[i],'scale',[TANK_SCALE]*3)
    dry={i:p for i,p in parts.items() if i not in weights}
    levels,volumes=capacity(dry,sail,bottom)
    m,v,mm,vm=totals(dry,sail)
    additional=(np.interp(STATIC,levels,volumes)-m)/11.
    mass=m+additional*12
    vol=v+additional
    joint=(mass*vm-vol*mm)/(vol*12*additional-mass*additional)
    assert abs(joint[0])<.5 and abs(joint[2])<26
    for i,shift in zip(weights,(-26,-9,9,26)):
        write_vector(parts[i],'scale',np.array([4.4,1.45,additional/(4*4.4*1.45)])/3)
        write_vector(parts[i],'position',[joint[0],-4.60,joint[2]+shift])
        parts[i].find('counterweight').set('density','12')
    set_tank_center(parts,tanks,sail)
    levels,volumes=capacity(parts,sail,bottom)
    low=vector(parts[low_id],'position')[1]
    mass,vol,_,_=totals(parts,sail)
    selected_volume=sum(measure(parts[i],sail)[1] for i in high_ids)
    slope_fraction=(mass+HALF*(vol-mass)-np.interp(low,levels,volumes))/selected_volume
    high=low+(HOVER-low)/slope_fraction
    assert 13.4<high<15.2,(slope_fraction,high)
    for i in high_ids:
        move_axis(parts[i],high)
    return high


def fit_power(ship,parts,engines,mass,drag,length):
    current=[int(parts[i].get('id')) for i in engines]
    target=thrust_needed(TARGET_FULL_SPEED,mass,drag,length)/.998
    options=[]
    for kind in sorted(POWER):
        options.append((current+[kind],None))
        for index in range(len(current)):
            options.append((current[:index]+[kind]+current[index+1:],index))
    feasible=[(types,index) for types,index in options
              if rated(types,mass)>=target]
    types,index=min(feasible,key=lambda option:(rated(option[0],mass)-target,option[1] is None))
    if index is None:
        i=ship.stock('Quiet propulsion',types[-1],(0,0,2),(0,180,180),(.10,)*3,'303537')
        node=ship.ship.findall('part')[-1]
        node.insert(0,ET.Element('engine',generateSmoke='False'))
        node.find('color').set('gloss','45')
        node.find('armor').set('value','50')
        parts[i]=node
        engines=list(engines)+[i]
    else:
        parts[engines[index]].set('id',str(types[index]))
    return list(engines)


def drag_geometry(parts,geometry,highest_sample):
    lo,hi=geometry.min((0,1)),geometry.max((0,1))
    ymin,ymax=lo[1],max(hi[1],highest_sample)
    width=hi[0]-lo[0]
    height=ymax-ymin
    length=hi[2]-lo[2]
    return float(np.clip((width*height)**.06-.74,.01,2.)),float(length),float(height)


def proof_shape(saved,source,after,before,roof,reference):
    wm={k:Surface(v) for k,v in [('after',after),('before',before),('obj',source)]}
    z=np.linspace(24.005,34.25,161)
    y=np.linspace(8.19,11.57,165)
    src,old,new=[half_widths(t,z,y) for t in (source,before,after)]
    relevant=(src>.025)&(old>.025)&(new>.025)
    tail=relevant & (z[None,:]<26.05) & (y[:,None]<11.15)&(y[:,None]>9.47)
    crest=[]
    for row in z:
        for x in np.linspace(-1.5,1.5,31):
            heights=[skin.outward(row,x) for skin in wm.values()]
            if all(a is not None for a in heights):
                crest.append(heights)
    c=np.asarray(crest)
    fitted={
        'aft_radial_abs_p95_before_after_mm':[(1000*np.percentile(abs(t-src)[relevant],95)) for t in [old,new]],
        'tail_outer_p95_before_after_mm':[(1000*np.percentile((t-src)[tail],95)) for t in [old,new]],
        'roof_height_abs_p95_before_after_mm':[(1000*np.percentile(abs(v-c[:,2]),95)) for v in c[:,:2].T],
    }
    return fitted


def run():
    ship=grouped(HERE/'Grouped_VMF.na')
    base,_=read(BASE)
    parts={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    groups=ship.groups
    # Only actual stock IDs are carried through this build.
    unknown=[i for i,p in parts.items() if p.get('id') not in CATALOG]
    for i in unknown:
        ship.ship.remove(parts.pop(i))
    if unknown:
        for ids in groups.values():
            ids[:]=[i for i in ids if i not in unknown]
    obj=Source(REF)
    source=obj.components('Sail_Submerged')[0]
    hull=triangles_for(ship,'Main hull','Round hull')
    rudder=triangles_for(ship,'Vertical rudders')
    general=triangles_for(ship,'Stern planes','Forward dive planes','Stern tips','Pump guide vanes')
    sail_id=groups['Sail'][0]
    before=evaluate_sail(BASE,base[sail_id],'Before')
    before_properties=advanced(BASE)
    add_sail_curve(before_properties,before)
    changed_rings=reform(parts[sail_id],source,hull)
    hull_path=HERE/'SailFit.na'
    ship.write(hull_path,limit=3200)
    after=evaluate_sail(hull_path,parts[sail_id],'After')
    sail=advanced(hull_path)
    add_sail_curve(sail,after)
    geometry=np.concatenate([hull,rudder,general,after])
    bottom=float(geometry[:,:,1].min())
    errors=proof_shape(parts,source,after,before,0,None)
    print('Sail',errors,flush=True)
    fittings=refit_fittings(parts,groups,before,after)
    digits=reseat_digits(parts,groups,after)
    tanks=[i for i in groups['Ballast'] if parts[i].get('id')=='101']
    trims=groups['Static trim weights']
    engines=groups['Quiet propulsion']
    report_old=json.loads((VERSION10/'Verification.json').read_text('utf-8'))
    *high_ids,low_id=report_old['displacement_supports']
    original=displacement_replay(base,before_properties,bottom)
    nominal,_=drag_geometry(base,geometry,0)[:2]
    top_height=max(np.ptp(unity_vertices(parts[i])[:,1])/2 for i in high_ids)
    high=correct_trim(parts,sail,tanks,trims,high_ids,low_id,bottom)
    drag,length,stat_height=drag_geometry(parts,geometry,high+top_height)
    prior_types=[int(base[i].get('id')) for i in engines]
    initial_hp=rated(prior_types,original[2])
    mass=totals(parts,sail)[0]
    engine_ids=fit_power(ship,parts,engines,mass,drag,length)
    high=correct_trim(parts,sail,tanks,trims,high_ids,low_id,bottom)
    ship.write(OUTPUT,limit=3200)
    saved,saved_groups=read(OUTPUT)
    assert sorted(sum(saved_groups.values(),[]))==sorted(saved)
    assert all(p.get('id') in CATALOG for p in saved.values())
    exact=advanced(OUTPUT)
    assert all(exact[k]==sail[k] for k in exact)
    assert len(saved)<=3200
    edited=set(fittings)|set(digits)|set(tanks)|set(trims)|set(high_ids)|set(engine_ids)|{sail_id}
    for i in set(base)-edited-set(unknown):
        assert ET.tostring(saved[i])==ET.tostring(base[i]),i
    drift=0.
    checked701=0
    for i,p in saved.items():
        if p.get('id')!='701':
            continue
        points=unity_vertices(p)
        f=points[F[:2]]
        face_normal=np.cross(f[:,1]-f[:,0],f[:,2]-f[:,0])
        assert points[:4,2].mean()>points[4:,2].mean() and np.all(face_normal[:,2]>0),i
        checked701+=1
        if i in high_ids:
            drift=max(drift,float(np.linalg.norm(points-unity_vertices(base[i]),axis=1).max()))
    assert drift<.00001
    assert all(saved[i].get('ignorePhysics')=='true' for i in set(fittings)|set(digits))
    levels,d,m,v,y0,y50,mm,vm=displacement_replay(saved,sail,bottom)
    assert abs(y0-STATIC)<.002 and abs(y50-HOVER)<.002
    assert y50-after[:,:,1].max()>.65
    log=heave(levels,d,bottom,m,y0,0,HALF,120.)
    assert abs(log[-1]['water_plane_y']-y50)<.005 and abs(log[-1]['downward_speed'])<.005
    tank_center=np.mean([vector(saved[i],'position') for i in tanks],axis=0)
    sub_center=(vm-HALF*(v-m)*tank_center)/(m+HALF*(v-m))
    assert max(abs((sub_center-mm/m)[[0,2]]))<.012
    inner={side:Surface(hull,0,side) for side in (-1,1)}
    clearance={}
    for i in tanks+trims:
        points=world(saved[i],STOCK[saved[i].get('id')+'_v'])
        clearance[i]=min(inner[1 if x>=0 else -1].outward(z,y,default=-99)-abs(x)
                         for x,y,z in points)
    assert min(clearance.values())>.04,clearance
    types=[int(saved[i].get('id')) for i in engine_ids]
    assert all(saved[i].find('engine').get('generateSmoke')=='False' for i in engine_ids)
    drag,length,stat_height=drag_geometry(saved,geometry,high+top_height)
    full=speed(types,m,drag,length)
    full_old=speed(prior_types,original[2],drag,length)
    half=speed(types,m,drag*(m+HALF*(v-m))/v,length)
    assert full>=29.1,(full,types)
    report={
        'input_sha256':digest(BASE),'reference_sha256':digest(REF),
        'baseline_sha256':digest(BASE),'candidate_sha256':digest(OUTPUT),
        'parts_before':len(base),'parts':len(saved),'sail_rings_adjusted':changed_rings,
        'stock_catalog_counts':dict(Counter(p.get('id') for p in saved.values())),
        'non_stock_removed':unknown,'fittings':fittings,'reseated_scale_parts':digits,
        'geometry':errors,'checked_forward_701':checked701,'maximum_unchanged_surface_drift_m':drift,
        'before_waterplane_y':original[4],'static_y_m':y0,'half_ballast_y_m':y50,
        'sail_depth_m':y50-after[:,:,1].max(),'ballast_scale':TANK_SCALE,
        'tank_capacity_before_m3':sum(measure(base[i],before_properties)[1] for i in tanks),
        'tank_capacity_m3':sum(measure(saved[i],sail)[1] for i in tanks),
        'draft_recovery':log,'mass_t':m,'displacement_volume_m3':v,'internal_clearance':clearance,
        'old_engine_types':prior_types,'engine_types':types,
        'old_effective_hp':initial_hp,'effective_hp':rated(types,m),
        'estimated_old_full_depth_knots':full_old,'estimated_full_depth_knots':full,
        'estimated_half_ballast_knots':half,'drag_geometry_height_m':stat_height,
        'game_runtime_test':False
    }
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k in ('parts','sail_rings_adjusted',
           'non_stock_removed','static_y_m','half_ballast_y_m','tank_capacity_before_m3','tank_capacity_m3',
           'old_engine_types','engine_types','old_effective_hp','effective_hp',
           'estimated_old_full_depth_knots','estimated_full_depth_knots','estimated_half_ballast_knots')},
           indent=2))


if __name__=='__main__':
    run()
