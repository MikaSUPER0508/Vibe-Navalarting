import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon,union_all
from shapely.affinity import affine_transform,scale as scale_polygon

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'955A_v8'))
from build_v8 import Ship,digest,mesh,read,triangles_for,unity_vertices
from check_v2 import F
from core import vector,world
from details import Surface
from native_geometry import rotation
from physics import advanced,speed
from sail_curve import mesh_read
from shape import PAINT
from gauges import GLYPHS,assemble,faces_samples
from trim import HALF,HOVER,STATIC,capacity,heave,hover_axes,measure,set_tank_center,totals,weights

BASE=HERE/'Input_955A_V9.na'
V8=HERE.parent/'955A_v8'
CANDIDATE=HERE/'955A_V10.na'


def grouped_source(baseline, current_groups, path):
    reference,groups=read(V8/'955A_V8.na')
    assert all(i in baseline and baseline[i].get('id')==p.get('id')
               for i,p in reference.items())
    for name,ids in current_groups.items():
        assert set(ids)&reference.keys()<=set(groups[name])
        groups[name].extend(i for i in ids if i not in reference)
    additional=sorted(set(baseline)-set(sum(groups.values(),[])))
    if additional:
        groups['Player additions']=additional
    assert sorted(sum(groups.values(),[]))==sorted(baseline)
    tree=ET.parse(BASE)
    parent=tree.find('ship')
    parent.remove(parent.find('partGroups'))
    panel=ET.SubElement(parent,'partGroups')
    for index,(name,ids) in enumerate(groups.items()):
        ET.SubElement(panel,'group',name=name,primary=str(ids[0]),
                      hotkey=str(index) if index<10 else '-1',ids=','.join(map(str,ids)))
    tree.write(path,encoding='utf-8',xml_declaration=True)
    return sorted(set(baseline)-reference.keys())


def add_sail_curve(data, triangles):
    levels=np.linspace(triangles[:,:,1].min(),triangles[:,:,1].max(),17)
    volumes=[]
    for height in levels:
        under=triangles[:,:,1]<=height
        full=triangles[under.all(axis=1)]
        normal=np.cross(full[:,1]-full[:,0],full[:,2]-full[:,0])[:,1]/2
        volume=np.sum(normal*(full[:,:,1].mean(axis=1)-height))
        for face in triangles[under.any(axis=1)&~under.all(axis=1)]:
            polygon=[]
            for a,b in zip(np.roll(face,1,axis=0),face):
                if (a[1]<=height)!=(b[1]<=height):
                    polygon.append(a+(b-a)*(height-a[1])/(b[1]-a[1]))
                if b[1]<=height:
                    polygon.append(b)
            a=polygon[0]
            for b,c in zip(polygon[1:],polygon[2:]):
                volume+=np.cross(b-a,c-a)[1]/2*((a[1]+b[1]+c[1])/3-height)
        volumes.append(volume)
    volumes=np.asarray(volumes)
    if volumes[-1]<0:
        volumes=-volumes
    assert np.all(np.diff(volumes)>0)
    exact=data['VolumeCubicMeters']
    assert abs(volumes[-1]-exact)<.001,(volumes[-1],exact)
    data['level']=levels.tolist()
    data['displacement']=(volumes*(exact/volumes[-1])).tolist()


def verify_gauges(rows,parts,sail,rudder):
    def silhouette(triangles):
        shape=union_all([Polygon(face) for face in triangles],grid_size=1e-7)
        x0,y0,x1,y1=shape.bounds
        w,h=x1-x0,y1-y0
        return affine_transform(shape,[1/w,0,0,1/h,-x0/w,-y0/h])

    def overlap(a,b):
        return float(a.intersection(b).area/a.union(b).area)

    glyphs=np.load(GLYPHS)
    surfaces={(group,sign):Surface(tri,0,sign)
              for group,tri in [('Sail draft scales',sail),('Stern rudder draft scales',rudder)]
              for sign in (-1,1)}
    for row in rows:
        side=row['side']
        skin=surfaces[row['group'],side]
        z=[]
        distances=[]
        seats=[]
        scores=[]
        for ch,i in zip(row['label'],row['digits']):
            part=parts[i]
            assert int(part.get('id'))==1157+int(ch)
            axes=rotation(part.find('rotation'))
            assert side*axes[0,2]>.88 and axes[1,1]>.84 and -side*axes[2,0]>.90
            glyph=glyphs[part.get('id')]
            top=glyph[(abs(glyph[:,:,2]-glyph[:,:,2].max())<.00002).all(1)]
            back=glyph[(abs(glyph[:,:,2]-glyph[:,:,2].min())<.00002).all(1)]
            visible=world(part,top)
            front=faces_samples(visible)
            rear=faces_samples(world(part,back))
            offsets=[side*x-skin.outward(zz,y) for x,y,zz in front]
            seat=[side*x-skin.outward(zz,y) for x,y,zz in rear]
            assert .0009<min(offsets)<max(offsets)<.0111,(i,min(offsets),max(offsets))
            assert max(seat)<-.001,(i,max(seat))
            assert abs(front[:,1].min()-row['y_world_m'])<.0001
            z.append(float(visible[:,:,2].mean()))
            projected=visible[:,:,[2,1]].copy()
            projected[:,:,0]*=side
            projected[:,:,1]-=projected[:,:,0]*axes[1,0]/(side*axes[2,0])
            actual=silhouette(projected)
            expected=silhouette(top[:,:,:2]*[-1,1])
            mirrored=scale_polygon(expected,xfact=-1,origin=(.5,.5))
            score,mirror_score=overlap(actual,expected),overlap(actual,mirrored)
            assert score>.99 and (ch in '018' or score>mirror_score+.04),(i,ch,score,mirror_score)
            scores.append({'instance':i,'digit':ch,'upright_overlap':score,'mirrored_overlap':mirror_score})
            distances.extend(offsets)
            seats.extend(seat)
        assert side*(z[1]-z[0])>0
        for i in row['ticks']:
            points=unity_vertices(parts[i])
            dt=[side*x-skin.outward(zz,y) for x,y,zz in points]
            assert min(dt)<-.001<0<max(dt)<.012,(i,dt)
            assert np.min(side*points[:,2])>side*z[1]
        assert all(parts[i].get('ignorePhysics')=='true' for i in row['digits']+row['ticks'])
        row.update(front_radial_min_mm=1000*min(distances),
                   front_radial_max_mm=1000*max(distances),
                   back_min_embedded_mm=-1000*max(seats),reading=scores)


def verify_interior(parts,ids,hull):
    stock=np.load(V8/'Stock.npz')
    surfaces={side:Surface(hull,0,side) for side in (-1,1)}
    proof={}
    for i in ids:
        part=parts[i]
        vertices=world(part,stock[part.get('id')+'_v'])
        clearance=[surfaces[1 if x>=0 else -1].outward(z,y)-abs(x) for x,y,z in vertices]
        assert min(clearance)>.08,(i,min(clearance))
        proof[i]=float(min(clearance))
    return proof


def run():
    baseline,old_groups=read(BASE)
    original=advanced(BASE)
    grouped=HERE/'Grouped_955A_V9.na'
    player_additions=grouped_source(baseline,old_groups,grouped)
    ship=Ship(grouped,excluded=set(),description='955A V10 | Y4.10 / 50% hover / draft scales')
    parts={int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    for i in player_additions:
        parts[i].find('color').set('gloss','45')
    sail_id,vertices,faces,normals=mesh_read(HERE/'Sail.txt')
    sail=world(parts[sail_id],vertices[faces])
    add_sail_curve(original,sail)
    hull=triangles_for(ship,'Main hull','Round hull')
    rudder=triangles_for(ship,'Vertical rudders')
    appendages=triangles_for(ship,'Stern planes','Forward dive planes','Stern tips','Pump guide vanes')
    geometry=np.concatenate([hull,rudder,appendages,sail])
    keel=float(hull[:,:,1].min())
    bottom=float(geometry[:,:,1].min())
    highest=float(geometry[:,:,1].max())
    marks=assemble(ship,parts,sail,rudder,keel)
    tanks=[i for i in ship.groups['Ballast'] if parts[i].get('id')=='101']
    assert len(tanks)==4
    before_tanks=sum(measure(parts[i],original)[1] for i in tanks)
    trims=weights(ship,parts,original,tanks,bottom)
    moved,high,low=hover_axes(parts,original,ship.groups['Main hull'],bottom)
    set_tank_center(parts,tanks,original)
    ship.write(CANDIDATE,limit=3200)
    saved,groups=read(CANDIDATE)
    assert sorted(sum(groups.values(),[]))==sorted(saved)
    check_sail=advanced(CANDIDATE)
    assert all(check_sail[k]==original[k] for k in check_sail)
    assert all(p.find('color').get('gloss')=='45' for p in saved.values())
    assert all(p.find('armor').get('value')==saved[i].find('armor').get('value')
               for i,p in baseline.items())
    assert all(saved[i].get('ignorePhysics')=='true' for group in PAINT for i in groups[group])
    assert set(baseline)-set(saved)==set()
    assert all(ET.tostring(p)==ET.tostring(saved[i])
               for i,p in baseline.items() if i not in set(moved+tanks+player_additions))
    for i in player_additions:
        parts[i].find('color').attrib.pop('gloss',None)
        assert ET.tostring(parts[i])==ET.tostring(baseline[i])
    checked=0
    shape_error=0.
    for i,p in saved.items():
        if p.get('id')!='701':
            continue
        vv=unity_vertices(p)
        front=vv[:4,2].mean()-vv[4:,2].mean()
        face=vv[F[:2]]
        facing=np.cross(face[:,1]-face[:,0],face[:,2]-face[:,0])[:,2]
        assert front>0 and np.all(facing>0),(i,front,facing)
        checked+=1
        if i in moved:
            original_shape=unity_vertices(baseline[i])
            shape_error=max(shape_error,float(np.linalg.norm(vv-original_shape,axis=1).max()))
    assert shape_error<.00001
    verify_gauges(marks,saved,sail,rudder)
    clearance=verify_interior(saved,tanks+trims,hull)
    levels,disp=capacity(saved,original,bottom)
    mass,volume,mm,vm=totals(saved,original)
    reserve=volume-mass
    eqdry=float(np.interp(mass,disp,levels))
    eqwet=float(np.interp(mass+HALF*reserve,disp,levels))
    force=9.81*(np.interp([eqwet-.30,eqwet+.30],levels,disp)-mass-HALF*reserve)
    tank_volume=sum(measure(saved[i],original)[1] for i in tanks)
    tank_center=np.mean([vector(saved[i],'position') for i in tanks],axis=0)
    net_lift=(vm-HALF*reserve*tank_center)/(mass+(1-HALF)*reserve)
    assert max(abs((net_lift-mm/mass)[[0,2]]))<.008
    assert abs(eqdry-STATIC)<.003 and abs(eqwet-HOVER)<.003 and eqwet-highest>.60
    assert force[0]<-200 and force[1]>200 and tank_volume>2.8*before_tanks
    log=heave(levels,disp,bottom,mass,eqdry,0.,HALF,140.)
    corrections=[heave(levels,disp,bottom,mass,eqwet+delta,HALF,HALF,100.)[-1]
                 for delta in (-.5,.5)]
    assert all(abs(p['water_plane_y']-eqwet)<.03 and abs(p['downward_speed'])<.005
               for p in [log[-1],*corrections]),(log[-1],corrections)
    width,height,length=np.ptp(geometry.reshape(-1,3),axis=0)
    highest_stat=max(vector(saved[i],'position')[1]+np.ptp(unity_vertices(saved[i])[:,1])/2
                     for i in moved)
    stat_height=max(height,highest_stat-bottom)
    drag=float(np.clip((width*stat_height)**.06-.74,.01,2.))
    engines=[int(saved[i].get('id')) for i in groups['Quiet propulsion']]
    assert all(saved[i].find('engine').get('generateSmoke').lower()=='false'
               for i in groups['Quiet propulsion'])
    report={
        'candidate_sha256':digest(CANDIDATE),'baseline_sha256':digest(BASE),
        'parts_before':len(baseline),'parts':len(saved),'groups_before':len(old_groups),
        'groups':len(groups),'user_added_parts_preserved':player_additions,
        'native_701_abcd_forward_checked':checked,
        'old_geometry_max_change_mm':shape_error*1000,
        'waterline_y_m':eqdry,'ballast_50_waterplane_y_m':eqwet,
        'highest_hull_point_y_m':highest,'depth_above_sail_m':eqwet-highest,
        'draft_from_visible_keel_m':eqdry-keel,'visible_keel_y_m':keel,
        'tank_ids':tanks,'tank_volume_before_m3':before_tanks,
        'tank_volume_after_m3':tank_volume,'tank_center':tank_center.tolist(),
        'interior_radial_clearance_m':clearance,'internal_weights':trims,
        'dry_mass_t':mass,'full_volume_m3':volume,'reserve_equivalent_t':reserve,
        'center_of_mass':(mm/mass).tolist(),'net_lift_center_at_half':net_lift.tolist(),
        'half_loading_restoring_force_kn_at_minus_plus_0_3_m':force.tolist(),
        'displacement_support_y_m':[low,high],'displacement_supports':moved,
        'draft_scale_rows':marks,'submergence_replay':log,
        'recovery_from_half_meter_replay_final':corrections,
        'displacement_curve':np.c_[levels,disp].tolist(),
        'propulsion_types':engines,'approx_height_for_drag_m':float(stat_height),
        'estimated_hud_knots_at_half_ballast':speed(engines,mass,drag*(mass+HALF*reserve)/volume,length),
        'game_runtime_test':False
    }
    (HERE/'Verification.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('parts','waterline_y_m','ballast_50_waterplane_y_m',
          'depth_above_sail_m','tank_volume_after_m3','internal_weights','estimated_hud_knots_at_half_ballast')},
          indent=2))
    print('rows:',len(marks),'supports:',len(moved),'least internal clearance:',min(clearance.values()))


if __name__=='__main__':
    run()
