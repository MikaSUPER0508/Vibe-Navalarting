from math import sqrt
from pathlib import Path
import struct

from model import ids, native, np, xml_xyz


def engine_inputs():
    from prefab import UnityPy
    game=Path('D:/Steam/steamapps/common/NavalArt/NavalArt_Data')
    assets=UnityPy.load(str(game/'globalgamemanagers'),str(game/'resources.assets'))
    records=dict(next(a.read().m_Container for a in assets.objects if a.type.name=='ResourceManager'))
    engine=records['parts/281'].read();propeller=records['parts/7'].read()
    for c in engine.m_Component:
        attr=c.component.deref()
        if attr.type.name=='MonoBehaviour' and attr.read(check_read=False).m_Script.read().m_ClassName=='Part_Engine':
            engine_hp=float(struct.unpack_from('<f',attr.get_raw_data(),64)[0]);break
    assert 40000<engine_hp<60000,engine_hp
    box=next(c.component.read().m_Size for c in propeller.m_Component if c.component.type.name=='BoxCollider')
    return engine_hp,np.array([box.x,box.y,box.z])


def estimate(parts,groups,actual,hydro):
    hull=set(i for name in ('Topsides','Underwater hull','Waterline','Waterline lower') for i in ids(groups[name]))
    cloud=np.concatenate([actual[i].reshape(-1,3) for i in hull]);width,_,length=np.ptp(cloud,axis=0)
    drag=float(np.clip((width*length)**.06-.74,.01,2.))
    mass=hydro['mass_t'];ratio=mass/hydro['total_accounted_volume_m3'];v=35.
    # The battle HUD labels the raw Rigidbody velocity magnitude as knots.
    # Friction at equilibrium follows the four legacy drag points plus damping.
    normal=drag*ratio*(4*v*v+mass*v)
    wave=mass*max(0,v-2.43*sqrt(length))**2*ratio
    engine_hp,size=engine_inputs()
    prop_ids=[]
    for i,p in parts.items():
        if p.get('id')!='7':continue
        r=native.rotation(p.find('rotation'));assert r[2,2]>.99999
        radius=float(np.max(r@(size*xml_xyz(p.find('scale'))))/2)
        assert float(p.find('position').get('y'))+radius<hydro['static_waterline_y_m']
        prop_ids.append(i)
    assert len(prop_ids)==2
    engines=[i for i,p in parts.items() if p.get('id')=='281'];assert len(engines)==2
    total=engine_hp+engine_hp**.95+(mass/1000)**.3
    return dict(target_display_knots=35.,engine_hp_required=float((normal+wave)*v/109.5),installed_engine_hp_estimate=total,
                length_m=float(length),beam_m=float(width),propeller_ids=prop_ids,engine_ids=engines,rated_engine_hp=engine_hp,
                drag_coefficient=drag,relative_immersion=ratio,steady_drag=float(normal+wave),extra_wave_drag=float(wave),
                conditions='NavalArt calm water, upright straight course, full gear, healthy and fully submerged propellers')
