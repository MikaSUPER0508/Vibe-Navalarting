from itertools import combinations_with_replacement
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET

import numpy as np

from build_v4 import MANAGED
from core import vector,world

HERE=Path(__file__).resolve().parent
CATALOG={str(p['id']):p for p in json.loads((HERE.parents[1]/'work/native_catalog/raw.json').read_text('utf-8-sig'))
         if 'id' in p and not p.get('mod')}
ENGINE_PATH=Path.home()/'Documents/Codex/2026-11-28/new-chat-2/work/stock_engines.json'
POWER={int(k):v['fields']['power'] for k,v in json.loads(ENGINE_PATH.read_text('utf-8-sig')).items()
       if int(k)!=98}
PREF=('a','b','c','d','i','ii','iii','iv')
STEP=.02
SPEED=29.


def advanced(path):
    call=subprocess.run(['dotnet',str(HERE/'SailPhysics.exe'),str(MANAGED),str(path)],
                        check=True,capture_output=True,text=True)
    output={}
    for line in call.stdout.splitlines():
        name,*entries=line.split()
        values=list(map(float,entries))
        output[name]=values[0] if len(values)==1 else values
    assert set(output)>={'MassTonnes','VolumeCubicMeters','LocalCenter','Min','Max'}
    return output


def change_armor(parts, value):
    for p in parts.values():
        p.find('armor').set('value',str(value))
        if p.get('id')=='1669':
            node=p.find('./advancedHullDesign/payload')
            cfg=json.loads(node.text)
            assert not cfg['armor']['regions']
            cfg['armor']['baseMillimetres']=float(value)
            node.text=json.dumps(cfg,separators=(',',':'))


def measure(p,armor,exact):
    pos=vector(p,'position')
    shape=np.float32(vector(p,'scale',1))
    scale=np.abs(np.prod(shape,dtype=np.float32))
    kind=p.get('id')
    rho=np.clip(max(0,armor)*.008,.1,100.)
    if kind=='701':
        attr=p.find('vertexData').attrib
        dims=np.ptp(np.float32([[float(attr[k+a]) for a in 'xyz'] for k in PREF]),axis=0)
        vol=max(np.float32(.01),np.prod(dims,dtype=np.float32))*scale
    elif kind=='0':
        attr=p.find('data').attrib
        dims=[float(attr['height']),float(attr['length']),
              max(float(attr['frontWidth']),float(attr['backWidth']))]
        vol=max(np.float32(.01),np.prod(np.float32(dims),dtype=np.float32))*scale
    elif kind=='1669':
        assert np.max(abs(shape-1))<1e-7
        vol=exact['VolumeCubicMeters']
        mass=exact.get('MassTonnes',vol*rho)
        return world(p,np.array(exact['LocalCenter'])),vol,mass
    else:
        spec=CATALOG[kind]
        vol=spec['volume']*scale
        if spec['cl']==4:
            rho=spec['density']
        if spec['weight']>=0:
            return pos,spec['weight'],spec['weight']
        cw=p.find('counterweight')
        if cw is not None:
            rho=float(cw.get('density'))
    return pos,float(np.float32(vol)),float(np.float32(vol*rho))


def curve(parts,armor,sail):
    rows=sorted((float(np.float32(vector(p,'position')[1])),measure(p,armor,sail)[1])
                for p in parts.values() if p.get('id')!='1669')
    keys=[]
    for y,v in rows:
        if v<=0:
            continue
        if keys and y-keys[-1][0]<.001:
            keys[-1][1]=float(np.float32(keys[-1][1]+v))
        else:
            keys.append([y,v])
    keys=np.array(keys)
    return keys[:,0],np.cumsum(keys[:,1],dtype=np.float32).astype(float)


def hydro(parts,armor,sail,white):
    heights,accum=curve(parts,armor,sail)
    positions,volume,mass=zip(*(measure(p,armor,sail) for p in parts.values()))
    m=float(np.cumsum(mass,dtype=np.float32)[-1])
    v=float(np.sum(volume))
    return {'mass_t':m,'volume_m3':v,'reserve_t':v-m,
            'waterline_y_m':float(np.interp(m,accum,heights)),
            'float_volume_at_white_m3':float(np.interp(white,heights,accum)),
            'center_mass':np.average(positions,axis=0,weights=mass).tolist(),
            'center_volume':np.average(positions,axis=0,weights=volume).tolist()}


def rated(kinds,mass):
    powers=sorted(POWER[k] for k in kinds)
    return max(powers)+sum(value**max(.1,1-.05*i) for i,value in enumerate(powers) if i)+(
        mass/1000.)**.3


def thrust_needed(v,mass,drag,length):
    resistance=mass*max(0.,v-2.43*np.sqrt(length))**2
    linear=mass*drag*v/(1-drag*STEP)
    quadratic=4*drag*v*v
    return (linear+quadratic+resistance)*v/109.5


def speed(kinds,mass,drag,length):
    lo,hi=0.,60.
    p=rated(kinds,mass)
    for _ in range(50):
        mid=(lo+hi)/2
        if thrust_needed(mid,mass,drag,length)<p:
            lo=mid
        else:
            hi=mid
    return (lo+hi)/2


def install_systems(ship,parts,datum,geometry,sail_initial):
    exact={k:v for k,v in sail_initial.items() if k!='MassTonnes'}
    width,height,length=np.ptp(geometry.reshape(-1,3),axis=0)
    drag=float(np.clip((width*height)**.06-.74,.01,2.))
    y=-1.15
    tank_ids=[]
    for z in (-48.,-16.,16.,48.):
        i=ship.stock('Ballast',101,(0,y,z),(0,90,0),(.55,)*3,'353C3E')
        parts[i]=ship.ship.findall('part')[-1]
        tank_ids.append(i)
    fin_ids=[]
    for sign in (-1,1):
        i=ship.stock('Dive control',106,(sign*5.8,.43,69.55),(0,0,180 if sign<0 else 0),
                     (.18,)*3,'282C2F')
        parts[i]=ship.ship.findall('part')[-1]
        fin_ids.append(i)
    estimate=hydro(parts,90,exact,datum)['float_volume_at_white_m3']
    need=thrust_needed(SPEED,estimate,drag,length)
    configs=[]
    for count in (1,2,3,4):
        for engine in combinations_with_replacement(sorted(POWER),count):
            error=abs(rated(engine,estimate)-need)
            configs.append((error,count,engine))
        if min(p[0] for p in configs)<need*.0006:
            break
    _,_,kinds=min(configs,key=lambda p:(p[0],p[1]))
    engine_ids=[]
    for j,kind in enumerate(kinds):
        i=ship.stock('Quiet propulsion',kind,(0,0,-4+2*j),(0,0,0),(.10,)*3,'303537')
        node=ship.ship.findall('part')[-1]
        node.insert(0,ET.Element('engine',generateSmoke='False'))
        parts[i]=node
        engine_ids.append(i)

    desired=hydro(parts,90,exact,datum)['float_volume_at_white_m3']
    mass13=sum(measure(p,13,exact)[2] for p in parts.values())
    mass14=sum(measure(p,14,exact)[2] for p in parts.values())
    armor=int(np.floor(13+(desired-mass13)/(mass14-mass13)))
    assert 12<armor<125
    change_armor(parts,armor)
    before_trim=hydro(parts,armor,exact,datum)
    mass_delta=before_trim['float_volume_at_white_m3']-before_trim['mass_t']
    assert mass_delta>=-.006
    size=max(1.,mass_delta/14)
    dims=np.array([2.2,1.5,size/3.3])
    center=[0,-2.15,before_trim['center_mass'][2]]
    trim=ship.stock('Ballast',1629,center,(0,0,0),dims/3,'393B37',physical=False)
    p=ship.ship.findall('part')[-1]
    parts[trim]=p
    p.insert(0,ET.Element('counterweight',density=f'{1+mass_delta/size:.10g}'))
    change_armor(parts,armor)
    # Place the equal ballast modules symmetrically around the submerged trim point.
    without={i:p for i,p in parts.items() if i not in tank_ids}
    moments=hydro(without,armor,exact,datum)
    average=(moments['volume_m3']*np.array(moments['center_volume'])-
             moments['mass_t']*np.array(moments['center_mass']))/moments['reserve_t']
    for i,z in zip(tank_ids,(-48,-16,16,48)):
        p=parts[i].find('position')
        p.set('x',f'{average[0]:.9g}')
        p.set('z',f'{average[2]+z:.9g}')
    return {'armor_mm':armor,'engines':engine_ids,'engine_types':list(kinds),
            'estimated_power_needed':need,'drag':drag,'fit_length':float(length),
            'tanks':tank_ids,'fins':fin_ids,'trim':trim,'white_y_m':datum}
