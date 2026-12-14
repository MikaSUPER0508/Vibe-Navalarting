from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import os
import struct
import xml.etree.ElementTree as ET

from survey_v37 import D, native, np, xml_xyz, ids

TARGET=12000.
WATER=0.
MASS_HEIGHT=2.4
F=np.float32
MARKER='.na red hull / waterline lower boundary'
CUSTOM='美国现代标识灯1'
MASS_TABLE=D/'MassPrefabs.json'


def custom_template():
    fn=D/f'{CUSTOM}.napart'
    if not fn.exists():
        fn=Path.home()/f'AppData/LocalLow/RZEntertainment/NavalArt/CustomParts/{CUSTOM}/{CUSTOM}.napart'
    data=ET.parse(fn).find('customPart')
    return list(data.findall('part')),sha256(fn.read_bytes()).hexdigest(),fn


def prep_spec(wanted):
    if MASS_TABLE.exists():
        data=json.loads(MASS_TABLE.read_text('utf-8'))
        if wanted<=data['parts'].keys():
            return data
    from prefab import UnityPy
    game=Path(os.environ.get('NAVALART_DATA','D:/Steam/steamapps/common/NavalArt/NavalArt_Data'))
    env=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
    records=dict(next(o.read().m_Container for o in env.objects if o.type.name=='ResourceManager'))
    result={}
    for key in sorted(wanted,key=int):
        prefab=records[f'parts/{key}'].read()
        attr=next(p.component.deref() for p in prefab.m_Component if p.component and p.component.type.name=='MonoBehaviour'
                  and p.component.deref().read(check_read=False).m_Script.read().m_ClassName=='PartAttribute')
        raw=attr.get_raw_data();offset=40
        for _ in range(2):
            size=struct.unpack_from('<I',raw,offset)[0]
            offset=(offset+4+size+3)&~3
        _,_,rho,vol,weight,_,_,cl,_,_,_,armor=struct.unpack_from('<ii4f6i',raw,offset)
        result[key]=dict(density=rho,volume=vol,weight=weight,part_class=cl,armor=armor)
    data=dict(parts=result,assembly_sha256=sha256((game/'Managed/Assembly-CSharp.dll').read_bytes()).hexdigest())
    MASS_TABLE.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    return data


def density(armor):
    return min(F(100),max(F(.1),F(max(0,armor))*F(.008)))


def stats(p,spec,scale_factor=1):
    size=F(abs(np.prod(xml_xyz(p.find('scale')).astype(F),dtype=F)))*F(scale_factor)
    code=p.get('id');model=spec[code]
    if code=='701':
        v=p.find('vertexData')
        span=np.ptp(np.array([[float(v.get(s+axis)) for axis in 'xyz'] for s in native.PRE],dtype=F),axis=0)
        volume=F(max(F(.01),span[0]*span[1]*span[2])*size)
    elif code=='0':
        q=p.find('data')
        volume=F(max(F(.01),F(q.get('height'))*F(q.get('length'))*max(F(q.get('frontWidth')),F(q.get('backWidth'))))*size)
    else:
        volume=F(model['volume']*size)
    a=int(round(float(p.find('armor').get('value')))) if model['part_class']==0 else model['armor']
    rho=F(model['density']) if model['part_class']==4 else density(a)
    if model['weight']>=0:
        return F(model['weight']),F(model['weight']*size)
    return F(volume*rho),volume


def rows(parts,spec,subparts):
    placements=[];weights=[];volumes=[];row_ids=[]
    for i,p in parts.items():
        position=xml_xyz(p.find('position'))
        if p.get('isCustomPart','').lower()=='true':
            assert p.get('partName')==CUSTOM
            attr=p.find('customPart')
            c=np.array([float(attr.get('c'+axis)) for axis in 'xyz'])
            scale=xml_xyz(p.find('scale'));frame=native.rotation(p.find('rotation'))
            for q in subparts:
                loc=position+frame@((xml_xyz(q.find('position'))-c)*scale)
                m,v=stats(q,spec,abs(float(np.prod(scale))))
                placements.append(loc);weights.append(m);volumes.append(v);row_ids.append(i)
        else:
            m,v=stats(p,spec)
            placements.append(position);weights.append(m);volumes.append(v);row_ids.append(i)
    return np.array(row_ids),np.array(placements,dtype=F),np.array(weights,dtype=F),np.array(volumes,dtype=F)


def displacement_curve(y,v):
    order=np.argsort(y,kind='stable')
    bins=[]
    for h,value in zip(y[order],v[order]):
        if value<=0:
            continue
        if bins and abs(bins[-1][0]-h)<F(.001):
            bins[-1][1]=F(bins[-1][1]+value)
        else:
            bins.append([h,value])
    h,x=np.array(bins,dtype=F).T
    return np.r_[h[0]-F(.01),h],np.r_[F(0),np.cumsum(x,dtype=F)]


def as_report(data):
    _,pos,m,v=data
    h,vol=displacement_curve(pos[:,1],v)
    mass=float(np.cumsum(m,dtype=F)[-1])
    center_mass=np.average(pos,weights=m.astype(float),axis=0)
    center_buoyancy=np.average(pos,weights=v.astype(float),axis=0)
    return dict(mass_t=mass,static_waterline_y_m=float(np.interp(mass,vol,h)),
                target_waterline_y_m=WATER,volume_at_target_m3=float(np.interp(WATER,h,vol)),
                total_accounted_volume_m3=float(vol[-1]),center_mass_m=center_mass.tolist(),
                center_buoyancy_m=center_buoyancy.tolist(),
                mass_minus_buoyancy_m=(center_mass-center_buoyancy).tolist())


def adjust_armor(b,parts,spec,sub,which):
    keys,pos,mass,v=rows(parts,spec,sub)
    selected=np.isin(keys,list(which))
    factors=np.column_stack((np.ones(len(pos)),pos[:,1]/8,pos[:,2]/75))
    center_buoyancy_z=np.average(pos[:,2],weights=v.astype(float))
    target=TARGET*np.array([1,MASS_HEIGHT/8,center_buoyancy_z/75])-mass[~selected]@factors[~selected]
    fields=factors[selected];vol=v[selected].astype(float);w=vol*.008

    # Solve mass and the two trim moments while keeping a smooth armor gradient.
    coeff=np.linalg.solve(fields.T@(w[:,None]*fields),target)
    for _ in range(30):
        continuous=fields@coeff
        free=continuous>13
        error=target-(w*np.maximum(13,continuous))@fields
        if np.linalg.norm(error)<1e-7:
            break
        coeff+=np.linalg.solve(fields[free].T@(w[free,None]*fields[free]),error)
    levels=np.maximum(13,np.rint(fields@coeff)).astype(int)
    rounded_mass=(v[selected]*(levels.astype(F)*F(.008))).astype(F)
    for _ in range(70):
        error=target-rounded_mass@fields
        shift=np.array([-1,1])[:,None]
        value=(v[selected]*(np.maximum(13,levels+shift).astype(F)*F(.008))).astype(F)
        residual=error-(value-rounded_mass)[...,None]*fields
        score=np.linalg.norm(residual,axis=2)
        a,j=np.unravel_index(score.argmin(),score.shape)
        if score[a,j]>=np.linalg.norm(error)-1e-10:
            break
        levels[j]+=shift[a,0];rounded_mass[j]=value[a,j]

    # Finish at the game's accumulation precision with a small armor correction.
    where=np.flatnonzero(selected);mass[selected]=rounded_mass
    baseline=abs(float(np.cumsum(mass,dtype=F)[-1])-TARGET)
    best=(baseline,None,0)
    for j in np.argsort(vol)[:185]:
        index=where[j];old=mass[index]
        for delta in (-8,-5,-3,-2,-1,1,2,3,5,8):
            if levels[j]+delta<13:
                continue
            mass[index]=F(v[index]*density(levels[j]+delta))
            err=abs(float(np.cumsum(mass,dtype=F)[-1])-TARGET)
            if err<best[0]:
                best=(err,j,delta)
        mass[index]=old
    if best[1] is not None:
        levels[best[1]]+=best[2]
    for i,a in zip(keys[selected].tolist(),levels.tolist()):
        reason='Distribute underwater armor for the game displacement and center of mass'
        if i not in b.changed:
            parts[i]=b.touch(i,reason)
        if parts[i].find('armor').get('value')!=str(a):
            parts[i].find('armor').set('value',str(a))
    return {int(a):n for a,n in Counter(levels).items()}


def shift_pivots(b,parts,spec,sub,moved,datum_parts):
    key,positions,_,v=rows(parts,spec,sub); mask=np.isin(key,list(moved))
    center_mask=np.isin(key,list(moved|datum_parts))
    dx=-float(v.astype(float)@positions[:,0])/float(v[center_mask].sum(dtype=float))
    datum_offset=-.50
    y=positions[:,1]+np.isin(key,list(datum_parts))*datum_offset
    def at(up):
        h,w=displacement_curve((y+mask*up).astype(F),v)
        return float(np.interp(WATER,h,w))

    # End before the shifted second strake reaches the unshifted Y=1 strake.
    lo,hi=2.05,2.85
    assert at(lo)>TARGET>at(hi),(at(lo),at(hi))
    for _ in range(46):
        mid=(lo+hi)*.5
        if at(mid)>TARGET:
            lo=mid
        else:
            hi=mid
    dy=min((lo,hi),key=lambda a:abs(at(a)-TARGET))
    maximum=0.
    for i in moved|datum_parts:
        reason='Compensate the hull pivot for the marked waterline and transverse buoyancy center'
        p=b.touch(i,reason);parts[i]=p;b.reason[i]=reason;v0,_=native.mesh(p)
        pos=p.find('position');old=xml_xyz(pos)
        pos.set('x',native.fmt(old[0]+dx,8))
        pos.set('y',native.fmt(old[1]+(dy if i in moved else datum_offset),8))
        xyz=((xml_xyz(pos)-old)@native.rotation(p.find('rotation')))/xml_xyz(p.find('scale'))
        vd=p.find('vertexData')
        for k in native.PRE:
            for ax,w in zip('xyz',xyz):
                if abs(w)>1e-11:
                    vd.set(k+ax,native.fmt(float(vd.get(k+ax))-w,8))
        v1,_=native.mesh(p)
        maximum=max(maximum,float(np.linalg.norm(v1-v0,axis=1).max()))
    assert maximum<.00001,maximum
    return dy,datum_offset,dx,maximum


def tune(b):
    parts={i:b.changed.get(i,p) for i,p in b.old.items() if i not in b.removed}|b.parts
    sub,custom_hash,_=(custom_template() if any(p.get('isCustomPart','').lower()=='true' for p in parts.values())
                       else ([],None,None))
    wanted={p.get('id') for p in list(parts.values())+sub if p.get('isCustomPart','').lower()!='true'}
    spec=prep_spec(wanted)
    old=as_report(rows(b.old,spec['parts'],sub))
    # The latest source contains an internal mass block. Retain its envelope
    # and remove excess density before redistributing mass in the lower hull.
    ballast=609
    assert b.old[ballast].get('id')=='5' and b.old[ballast].find('armor').get('value')=='250'
    parts[ballast]=b.touch(ballast,'Reduce the internal ballast block armor for 12000 tonnes')
    parts[ballast].find('armor').set('value','12')
    which={i for i in ids(b.groups['Underwater hull']) if b.old[i].get('id')=='701' and
           float(b.old[i].find('armor').get('value'))<=12 and b.old[i].get('ignorePhysics') is None}
    shifted={i for i in which if float(b.old[i].find('position').get('y'))>=-2.01}
    datum_parts={i for i in ids(b.groups['Waterline lower']) if b.old[i].get('id')=='701' and
                 float(b.old[i].find('position').get('y'))==WATER}
    dy,datum_dy,dx,maxdiff=shift_pivots(b,parts,spec['parts'],sub,shifted,datum_parts)
    armor=adjust_armor(b,parts,spec['parts'],sub,which)
    after=as_report(rows(parts,spec['parts'],sub))
    assert abs(after['mass_t']-TARGET)<.018 and abs(after['static_waterline_y_m']-WATER)<.001 and abs(after['volume_at_target_m3']-TARGET)<.1,(old,after,dy)
    center_error=after['mass_minus_buoyancy_m']
    assert abs(center_error[0])<.007 and abs(center_error[2])<.02 and center_error[1]<-2,after
    b.evidence['hydro']=dict(before=old,after=after,waterline_datum=MARKER,armor_counts=armor,pivots=len(shifted),
                             pivot_offset_y_m=dy,band_pivots=len(datum_parts),band_pivot_offset_y_m=datum_dy,
                             pivot_offset_x_m=dx,center_mass_target_y_m=MASS_HEIGHT,
                             internal_ballast_armor_mm=dict(id=ballast,before=250,after=12),
                             max_world_vertex_drift_m=maxdiff,source_assembly=spec['assembly_sha256'],
                             saved_custom_prefab_sha256=custom_hash,game_load=False)
    print('Hydro',after,'pivot offset',dy)
