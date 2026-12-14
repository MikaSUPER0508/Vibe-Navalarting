import xml.etree.ElementTree as ET

import numpy as np

from core import vector
from native_geometry import rotation
from physics import measure as stats


STATIC=4.1
HALF=.50
HOVER=12.55
STEP=.02
TANK_SCALE=.78
VERTEX_LABELS=('a','b','c','d','i','ii','iii','iv')


def measure(p,sail):
    return stats(p,float(p.find('armor').get('value')),sail)


def capacity(parts,sail,ybottom):
    rows=[]
    for p in parts.values():
        if p.get('id')!='1669':
            cap=measure(p,sail)[1]
            if cap:
                rows.append((np.float32(p.find('position').get('y')),np.float32(cap)))
    bins=[]
    for y,value in sorted(rows,key=lambda row:row[0]):
        if bins and y-bins[-1][0]<.001:
            bins[-1][1]=np.float32(bins[-1][1]+value)
        else:
            bins.append([y,value])
    y,d=np.asarray(bins).T
    y=np.r_[ybottom,y]
    d=np.r_[0,np.cumsum(d,dtype=np.float32)]
    sail_height=np.asarray(sail['level'])
    levels=np.unique(np.r_[y,sail_height])
    volumes=np.interp(levels,y,d)+np.interp(levels,sail_height,sail['displacement'])
    return levels,volumes


def totals(parts,sail):
    p,v,m=zip(*(measure(p,sail) for p in parts.values()))
    origins=np.array([vector(part,'position') for part in parts.values()])
    return (float(np.sum(m)),float(np.sum(v)),
            np.asarray(m)@np.array(p),np.asarray(v)@origins)


def write_vector(p,tag,v):
    for key,value in zip('xyz',v):
        p.find(tag).set(key,f'{float(value):.11g}')


def move_axis(p,height):
    prior=vector(p,'position')
    change=np.r_[0,height-prior[1],0]
    delta=rotation(p.find('rotation')).T@change/vector(p,'scale',1)
    v=p.find('vertexData')
    for key in VERTEX_LABELS:
        for col,axis in enumerate('xyz'):
            label=key+axis
            v.set(label,f'{float(v.get(label))-delta[col]:.12g}')
    write_vector(p,'position',prior+change)


def weights(ship,parts,sail,tanks,ybottom):
    for i in tanks:
        write_vector(parts[i],'scale',[TANK_SCALE]*3)
    keys,disp=capacity(parts,sail,ybottom)
    base_m,base_v,base_pm,base_pv=totals(parts,sail)
    delta=float(np.interp(STATIC,keys,disp))-base_m
    assert 500<delta<3000,delta
    added_volume=delta/11
    mass=base_m+12*added_volume
    volume=base_v+added_volume
    joint=(mass*base_pv-volume*base_pm)/(volume*12*added_volume-mass*added_volume)
    assert abs(joint[0])<.3 and abs(joint[2])<26,joint
    additions=[]
    for shift in (-26,-9,9,26):
        dims=np.array([4.4,1.45,added_volume/(4*4.4*1.45)])
        i=ship.stock('Static trim weights',1629,(joint[0],-4.60,joint[2]+shift),
                     (0,0,0),dims/3,'393B37',physical=False)
        node=ship.ship.findall('part')[-1]
        node.find('color').set('gloss','45')
        node.find('armor').set('value','92')
        node.insert(0,ET.Element('counterweight',density='12'))
        parts[i]=node
        additions.append(i)
    return additions


def hover_axes(parts,sail,hull,ybottom):
    mass,volume,_,_=totals(parts,sail)
    required=(volume-mass)*HALF
    candidates=[]
    for i in hull:
        p=parts[i]
        y=vector(p,'position')[1]
        if p.get('id')!='701' or y<4.71 or abs(vector(p,'position')[0])>.005:
            continue
        candidates.append((measure(p,sail)[1], i))
    candidates.sort(reverse=True)
    moved=[]
    moved_v=0.
    goal=required*1.42
    for cap,i in candidates:
        moved.append(i)
        moved_v+=cap
        if moved_v>=goal:
            break
    assert required+.10*required<moved_v<required*1.75
    lower=HOVER-.62
    reference=min((v,i) for v,i in candidates if i not in moved and v>2)[1]
    move_axis(parts[reference],lower)
    high=lower+(HOVER-lower)*moved_v/(moved_v-required)
    assert HOVER<high<15.1
    for i in moved:
        move_axis(parts[i],high)
    return moved+[reference],high,lower


def set_tank_center(parts,tanks,sail):
    dry={k:v for k,v in parts.items() if k not in tanks}
    mass,vol,mm,vm=totals(dry,sail)
    equiv=(vm-mm)/(vol-mass)
    old_z=np.array([vector(parts[i],'position')[2] for i in tanks])
    for i,z in zip(tanks,old_z-old_z.mean()):
        point=vector(parts[i],'position')
        point[[0,2]]=[equiv[0],equiv[2]+z]
        write_vector(parts[i],'position',point)


def heave(keys,d,base,mass,y,b,target,seconds,initial_v=0):
    """Level flat-water replay of the native spring/damper and ballast response."""
    total=d[-1]
    reserve=total-mass
    draft=np.interp(mass,d,keys)-base
    levels=np.linspace(base,base+draft,17)
    residual=np.maximum(0,1-np.interp(levels,keys,d)/mass)
    drag_length=np.clip(2*np.trapezoid(residual,levels),.25,4*draft)
    velocity=initial_v
    log=[]
    for i in range(round(seconds/STEP)):
        b+=np.clip(target-b,-.04*STEP,.04*STEP)
        sub=float(np.interp(y,keys,d))
        sample=max(.05,.05*(y-base))
        lo,hi=max(base,y-sample),y+sample
        stiffness=(np.interp(hi,keys,d)-np.interp(lo,keys,d))/(hi-lo)
        omega=min(6.,np.sqrt(max(0,9.81*stiffness/mass)))
        damping=min(1.,sub/mass)*(.3*omega*velocity+velocity*abs(velocity)/drag_length)
        limit=min(58.86,abs(velocity)/STEP)
        velocity+=STEP*(9.81*(mass+b*reserve-sub)/mass-np.clip(damping,-limit,limit))
        y+=STEP*velocity
        if (i+1)%round(5/STEP)==0:
            log.append({'seconds':(i+1)*STEP,'water_plane_y':y,'downward_speed':velocity,'ballast':b})
    return log
