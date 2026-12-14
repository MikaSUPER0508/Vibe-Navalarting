from copy import deepcopy

from revise_armor import (
    D, INPUT, MODEL, SIDE_DEPTH, END_DEPTH, DECK_DEPTH, ET, LIMIT, create, digest, json,
    mass_table, native, np, rows, as_report, save, xml_xyz,
)

TARGET = 20000.
TARGET_SAFE = 19999.998
RHO = 100.
BALLAST_Z = np.array([-39.,43.])
BALLAST_Y = -6.33
WIDTH = 1.68
HEIGHT = .32


def adjust_float(p, ratio, pivot_y):
    old = xml_xyz(p.find('position'))
    s = xml_xyz(p.find('scale'))
    p = deepcopy(p)
    p.find('scale').set('x',native.fmt(s[0]*ratio,10))
    p.find('position').set('y',native.fmt(pivot_y,9))
    v = p.find('vertexData')
    for key in native.PRE:
        attr = key+'y'
        v.set(attr,native.fmt(float(v.get(attr))+(old[1]-pivot_y)/s[1],9))
    return p


def ballast(i,v,x,z):
    a = 12500
    color = '636A6F'
    p = native._base(i,0,color,0,a,False)
    params = dict(length=v/(WIDTH*HEIGHT),height=HEIGHT,frontWidth=WIDTH,backWidth=WIDTH,
                  frontSpread=0,backSpread=0,upCurve=0,downCurve=0,heightScale=1,heightOffset=0)
    ET.SubElement(p,'data',**{k:native.fmt(s,9) for k,s in params.items()})
    return native._finish(p,[x,BALLAST_Y,z],[0,0,0],color,0,a,9)


def trim(b,last):
    old_trim = last['evidence']['trim']
    floating,ballasted = old_trim['tanks'],old_trim['ballast']
    old = b.old
    mass_spec = mass_table(old)
    start = as_report(rows(old,mass_spec,[]))
    a = {i:p for i,p in b.elements().items() if i not in floating+ballasted}
    pre = as_report(rows(a,mass_spec,[]))
    volume_needed = TARGET_SAFE-pre['volume_at_target_m3']
    original = {i:old[i] for i in floating}
    id0,loc0,m0,v0 = rows(original,mass_spec,[])
    original_volume = float(v0.sum(dtype=float))
    allocation = np.linalg.solve([[.1,RHO],[1.,1.]],
                                  [TARGET_SAFE-pre['mass_t'],volume_needed])
    pivot = {}
    for i,l in zip(id0,loc0):
        # Spread the adjustment through the existing submerged tanks and
        # retain their placement. The local vertices counter the pivot move.
        f = (float(l[2])+81.)/153.
        pivot[i] = (-.34 if l[1]<-.5 else -.12)-.17*f
    for _ in range(8):
        vf,vb = allocation
        ratio = vf/original_volume
        assert 0.<ratio<1. and vb>0.
        buoyancy = {i:adjust_float(old[i],ratio,pivot[i]) for i in floating}
        u = a|buoyancy
        _,at,m,v = rows(u,mass_spec,[])
        v_pos = v.astype(float)@at
        m_pos = m.astype(float)@at
        final_M = float(m.sum(dtype=float))+RHO*vb
        final_V = float(v.sum(dtype=float))+vb
        need = (final_M*v_pos-final_V*m_pos)/(RHO*final_V-final_M)
        ballast_volumes = np.linalg.solve([[1.,1.],BALLAST_Z],[vb,need[2]])
        assert min(ballast_volumes)>0.
        mass = {i:ballast(i,vol,need[0]/vb,z) for i,vol,z in zip(ballasted,ballast_volumes,BALLAST_Z)}
        final = as_report(rows({i:(buoyancy|mass|a)[i] for i in b.old if i not in b.removed},mass_spec,[]))
        if 0<=TARGET-final['mass_t']<.005 and abs(final['static_waterline_y_m'])<.0003:
            break
        error = np.array([TARGET_SAFE-final['mass_t'],TARGET_SAFE-final['volume_at_target_m3']])
        allocation += np.linalg.solve([[.1,RHO],[1.,1.]],error)
    assert 0<=TARGET-final['mass_t']<.005 and abs(final['static_waterline_y_m'])<.0003,final
    assert np.linalg.norm(np.array(final['mass_minus_buoyancy_m'])[[0,2]])<.006,final
    assert final['mass_minus_buoyancy_m'][1]<-.24,final
    b.changed.update(buoyancy)
    b.changed.update(mass)
    for i in floating+ballasted:
        b.reason[i] = 'Reuse submerged trim parts for the 20000 tonne waterline'
    return dict(before=start,thin_armour_without_auxiliary_trim=pre,after=final,
                reused_tanks=floating,reused_ballast=ballasted,buoyancy_width_ratio=float(ratio))


def build():
    b,_,last = create()
    hydro = trim(b,last)
    save(b)
    report = dict(input_sha256=digest(INPUT),sha256=digest(MODEL),parts=len(b.elements()),
                  changed=b.reason,removed=b.removed,physical_thickness_m=dict(
                      side=SIDE_DEPTH,horizontal=DECK_DEPTH,bulkhead=END_DEPTH),trim=hydro)
    assert report['parts']<=LIMIT
    (D/'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(hydro,ensure_ascii=False))


if __name__=='__main__':
    build()
