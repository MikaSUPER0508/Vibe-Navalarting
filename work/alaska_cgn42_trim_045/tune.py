from collections import Counter
from pathlib import Path
import sys, json, hashlib
import xml.etree.ElementTree as ET

D = Path(__file__).resolve().parent
WORK = D.parent
sys.path.insert(0,str(WORK/'alaska_v37'))
import hydro_v37 as hyd
from hydro_v37 import native, np
sys.path.insert(0,str(WORK/'alaska_hull'/'deps'))
from scipy.optimize import linprog, least_squares, brentq
from scipy.spatial.transform import Rotation
from scipy.special import expit

WATER = .45
DATUM_MARGIN = .1
TARGET = 20610.
SOURCE = D/'input.na'
OLD = WORK/'alaska_cgn42_armor_20000'
GAME = Path('D:/STEAM/steamapps/common/NavalArt/NavalArt_Data')
MOD = Path('D:/STEAM/steamapps/workshop/content/842780/2780164076/american radar set.namod')
SHELL = {'Underwater hull','Waterline lower','Waterline','Topsides','Main deck','Flight deck','Raised deck','Bow bulwark'}
REMOVED = {3307,3308}
LIVE = Path.home()/'AppData/LocalLow/RZEntertainment/NavalArt/ShipSaves/USS CGN-42 Alaska.na'
OUTPUT = D/'USS CGN-42 Alaska - Trim 20600t.na'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path):
    document = ET.parse(path)
    ship = document.getroot().find('ship')
    return document,ship,{int(p.get('instanceId')):p for p in ship.findall('part')}


def report(parts,spec):
    hyd.WATER = WATER
    result = hyd.as_report(hyd.rows(parts,spec,[]))
    result['center_distance_m'] = float(np.linalg.norm(result['mass_minus_buoyancy_m']))
    return result


def read_spec():
    table = json.loads((OLD/'MassPrefabs.json').read_text('utf-8'))
    assert digest(GAME/'Managed/Assembly-CSharp.dll')==table['assembly_sha256']
    assert digest(MOD)==table['mod_proxy']['sha256']
    return table


def structural_shell(ship, parts):
    members = {i for g in ship.iter('group') if g.get('name') in SHELL for i in hyd.ids(g)}
    return {i for i in members if parts[i].get('id') in ('701','0','5')
            and parts[i].get('ignorePhysics') is None}


def remove_auxiliary(ship,parts):
    for i in REMOVED:
        p = parts.pop(i)
        d = p.find('data')
        assert p.get('id')=='0' and p.find('armor').get('value')=='12' and d.get('frontWidth')=='7.8'
        ship.remove(p)
    for group in ship.iter('group'):
        ids = hyd.ids(group)
        if REMOVED.intersection(ids):
            assert int(group.get('primary')) not in REMOVED
            group.set('ids',','.join(str(i) for i in ids if i not in REMOVED))
    previous = json.loads((WORK/'alaska_cgn42_armor_lower'/'Build.json').read_text('utf-8'))['evidence']['trim']
    assert not set(previous['tanks']+previous['ballast']+[609,1343]).intersection(parts)


def local_vertices(p):
    d=p.find('vertexData')
    return np.array([[float(d.get(k+a)) for a in 'xyz'] for k in native.PRE])


def volumes(points):
    return np.maximum(.01,np.prod(np.ptp(points,axis=-2),axis=-1))


def capacity(parts, eligible):
    # Rotating a coordinate frame and counter-rotating its vertices keeps the
    # ship mesh fixed while the game's local bounding-box volume changes.
    vectors = np.concatenate((np.eye(3),-np.eye(3)))
    angles = np.arange(1.,25.01)
    turns = vectors[:,None,:]*np.radians(angles)[None,:,None]
    frames = Rotation.from_rotvec(turns.reshape(-1,3)).as_matrix()
    xyz=np.array([local_vertices(parts[i]) for i in eligible])
    measured=volumes(np.einsum('pva,fab->pfvb',xyz,frames))
    best=np.argmax(measured,axis=1)
    peak=measured[np.arange(len(xyz)),best]
    original=volumes(xyz)
    directions=turns.reshape(-1,3)[best]
    # Keep the adjustment distributed across the structure, with a cap on
    # every piece's countable volume relative to its original value.
    headroom=np.maximum(0,np.minimum(peak-original,1.4*original))
    return xyz,directions,original,headroom


def allocate(ship,parts,spec):
    shell=structural_shell(ship,parts)
    keys,pos,mass,vol=hyd.rows(parts,spec,[])
    base = report(parts,spec)
    eligible_mask = np.array([
        i in shell and y<.36 and parts[i].get('id')=='701' and
        parts[i].find('vertexData').get('sym')=='None' and
        np.all(hyd.xml_xyz(parts[i].find('scale'))==1)
        for i,y in zip(keys,pos[:,1])
    ])
    eligible=keys[eligible_mask]
    loc=pos[eligible_mask].astype(float)
    xyz,directions,original,headroom=capacity(parts,eligible)
    h_before,curve_before=hyd.displacement_curve(pos[:,1],vol)
    dry_trim_h=h_before[h_before<=WATER][-1]
    assert dry_trim_h > loc[:,1].max(), dry_trim_h
    v_moment=vol.astype(float)@pos.astype(float)
    all_armor=np.array([int(parts[i].find('armor').get('value')) for i in keys])
    hull_mask=np.isin(keys,list(shell))
    house_mask=~hull_mask & np.isin(keys,[
        i for i,p in parts.items() if p.get('id') in ('701','0','5')
        and p.get('ignorePhysics') is None
    ])
    coord_scales=np.array([4.,4.,25.])
    for candidate in (20610.,20600.,20620.,20590.,20630.,20580.,20640.,20560.,20660.,
                      20065.,20050.,20080.,20035.,20100.,20020.,20120.,20010.):
        needed=candidate+DATUM_MARGIN-base['volume_at_target_m3']
        v_total=float(vol.sum(dtype=float))+needed
        for addition,house_addition in [(12,8),(11,7),(12,7),(11,8),(12,9),(11,9),(13,5)]:
            armor=all_armor+addition*hull_mask+house_addition*house_mask
            rho=np.clip(armor*.008,.1,100.)
            baseline_mass=np.where(hull_mask|house_mask,rho*vol,mass)
            effective=rho[eligible_mask]
            coefficient=np.vstack((np.ones(len(eligible)),effective,
                ((effective[:,None]-candidate/v_total)*loc/coord_scales).T))
            delta_moment_target=(candidate*v_moment/v_total+
                candidate*np.array([0.,-.001,0.])-baseline_mass@pos.astype(float))/coord_scales
            target=np.r_[needed,candidate-baseline_mass.sum(),delta_moment_target]
            trial=linprog(np.zeros(len(eligible)),A_eq=coefficient,b_eq=target,
                bounds=list(zip(np.zeros(len(eligible)),headroom)),method='highs')
            if not trial.success:
                continue
            features=coefficient.T
            def residual(param):
                return (coefficient@(headroom*expit(features@param))-target)/needed
            result=least_squares(residual,np.zeros(features.shape[1]),max_nfev=1200,
                                 xtol=1e-13,gtol=1e-14,ftol=1e-13)
            allocation=headroom*expit(features@result.x)
            if np.linalg.norm(result.fun)>1e-8:
                continue
            print('trim solution',candidate,addition,house_addition,
                  np.round(np.quantile(allocation/original,[0,.25,.5,.75,1]),3))
            return (shell,keys[house_mask].tolist(),addition,house_addition,eligible,
                    xyz,directions,original,allocation,candidate)
    raise ValueError('No uniform hull-armor adjustment met all trim constraints')


def apply_tune(ship,parts,spec):
    shell,house,addition,house_addition,eligible,xyz,directions,original,allocation,target=allocate(ship,parts,spec)
    for members,increment in ((shell,addition),(house,house_addition)):
        for i in members:
            armor=parts[i].find('armor')
            armor.set('value',str(int(armor.get('value'))+increment))
    changed_frames=[]
    for i,v,direction,base,grow in zip(eligible,xyz,directions,original,allocation):
        if grow<1e-7:
            continue
        p=parts[int(i)]
        rotation=p.find('rotation')
        old=native.rotation(rotation)
        turn=brentq(lambda a:float(volumes(v@Rotation.from_rotvec(direction*a).as_matrix())-base-grow),0.,1.,xtol=1e-12)
        world_frame=old@Rotation.from_rotvec(direction*turn).as_matrix()
        euler=Rotation.from_matrix(world_frame).as_euler('zxy',degrees=True)
        for axis,angle in zip('zxy',euler):
            rotation.set(axis,native.fmt(angle%360,10))
        transform=old.T@native.rotation(rotation)
        data=p.find('vertexData')
        for key,vertex in zip(native.PRE,v@transform):
            for axis,value in zip('xyz',vertex):
                data.set(key+axis,native.fmt(value,10))
        changed_frames.append(int(i))
    return dict(shell_ids=sorted(shell),shell_addition_mm=addition,house_ids=sorted(house),
                house_addition_mm=house_addition,frame_ids=changed_frames,target=target)


def set_waterline_datum(parts):
    moved = []
    for i,p in parts.items():
        position = p.find('position')
        before = float(position.get('y'))
        if p.get('id')!='701' or abs(before-.4289303)>1e-7:
            continue
        delta = np.array([0.,WATER-before,0.])
        compensation = (delta @ native.rotation(p.find('rotation'))) / hyd.xml_xyz(p.find('scale'))
        position.set('y',native.fmt(WATER,10))
        data=p.find('vertexData')
        for k,v in zip(native.PRE,local_vertices(p)-compensation):
            for axis,x in zip('xyz',v):
                data.set(k+axis,native.fmt(x,10))
        moved.append(i)
    assert len(moved)==30
    return moved


def main():
    table=read_spec()
    spec=table['parts']
    tree,ship,parts=load(SOURCE)
    before=report(parts,spec)
    remove_auxiliary(ship,parts)
    from bow_fair import fair_bow
    from stern_name import add_name, verify_name
    bow=fair_bow(ship,parts)
    name=add_name(ship,parts)
    tune=apply_tune(ship,parts,spec)
    tune['datum_ids']=set_waterline_datum(parts)
    after=report(parts,spec)
    print('DONE',len(tune['shell_ids']),len(tune['frame_ids']),before,after)


if __name__ == '__main__':
    main()
