from extend_box import D, LIVE, INPUT, MODEL, digest, json, compose, make_save
from armor_box import native, np, ids, load, mass_table, rows, as_report
from upgrade import ET, xml_xyz, LIMIT
from bow import outer_face
from scipy.optimize import brentq

KEEL_BOUNDS = [-81.,-69.,-54.,-39.,-26.,-18.9,-5.,10.,27.,44.,59.,72.]
FLOAT_TIERS = ((-6.38,-1.93,.075),(-1.52,-.19,.275))
BALLAST_Y = -5.68
BALLAST_Z = np.array([-51.5,46.5])
BALLAST_RHO = 100.


def hull_skin(b):
    t = []
    for i in ids(b.groups['Underwater hull']):
        p = b.old[i]
        if p.get('id')!='701' or i>1320:
            continue
        q = b.mesh[i]
        if q[...,2].max()>-94 and q[...,2].min()<80 and q[...,1].max()>-6.65:
            t.append(q)
    return np.concatenate(t)


def safe_width(s,y,z):
    return min(side*outer_face(s,side,float(y),float(z))[0] for side in (-1,1))


def floats(s, bottom_limit, roof, margin):
    data = []
    for a,c in zip(KEEL_BOUNDS,KEEL_BOUNDS[1:]):
        if a==-26.:
            continue
        zall = np.linspace(a,c,19)
        q = s[(s[...,2].max(1)>a-.002)&(s[...,2].min(1)<c+.002)]
        for bottom in np.arange(bottom_limit,roof-.5,.10):
            try:
                foot = min(safe_width(q,bottom,z) for z in zall)
            except ValueError:
                continue
            if foot>.65:
                break
        else:
            raise ValueError(f'No tank bottom fits at Z={a} to {c}')
        yall = np.linspace(bottom,roof,19)
        limits = np.array([min(safe_width(q,y,z) for z in zall)-margin for y in yall])
        bot,top = limits[[0,-1]]
        assert min(bot,top)>.4,(a,c,bot,top)
        p = np.linspace(bot,top,19)
        correct = min(1.,float(np.min(limits/p)))-.005
        bot,top = p[[0,-1]]*correct
        data.append(dict(z0=a+.008,z1=c-.008,x0=bot,x1=top,
                         y0=float(bottom),y1=roof))
    return data


def buoyancy_part(b,row,ratio):
    x0,x1 = [row[k]*ratio for k in ('x0','x1')]
    y0,y1,z0,z1 = [row[k] for k in ('y0','y1','z0','z1')]
    v = np.array([[x1,y1,z1],[-x1,y1,z1],[x0,y0,z1],[-x0,y0,z1],
                  [x1,y1,z0],[-x1,y1,z0],[x0,y0,z0],[-x0,y0,z0]])
    i = b.next
    p = native.make_vertex_hull(i,v,color='636A6F',armor=12,physics=False,decimals=8)
    # Use the top of each tank as the game buoyancy entry. Leave its world mesh fixed.
    old = xml_xyz(p.find('position'))
    origin = old.copy()
    origin[1] = y1
    p.find('position').set('y',native.fmt(y1,8))
    vdata = p.find('vertexData')
    for k,q in zip(native.PRE,v):
        vdata.set(k+'y',native.fmt(q[1]-origin[1],8))
    n,f = native.mesh(p)
    assert abs(n-v).max()<1e-7
    b.parts[i] = p
    b.added[i] = dict(group='Underwater hull',kind='buoyancy tank',grade=12)
    b.next += 1
    return i


def ballast_part(b,i,volume,position):
    width,height = 2.8,.70
    length = volume/(width*height)
    armor = 12500
    p = native._base(i,0,'636A6F',0,armor,False)
    data = dict(length=length,height=height,frontWidth=width,backWidth=width,frontSpread=0,
                backSpread=0,upCurve=0,downCurve=0,heightScale=1,heightOffset=0)
    ET.SubElement(p,'data',**{k:native.fmt(v,9) for k,v in data.items()})
    return native._finish(p,position,[0,0,0],'636A6F',0,armor,9)


def trim_ship(b):
    p = b.elements()
    spec = mass_table(p)
    baseline = as_report(rows(b.old,spec,[]))
    armor_only = as_report(rows(p,spec,[]))
    keys,at,m,v = rows(p,spec,[])
    V = float(v.sum(dtype=float))
    base_M = armor_only['mass_t']
    base_W = armor_only['volume_at_target_m3']
    v_moment = v.astype(float)@at
    m_moment = m.astype(float)@at
    skin = hull_skin(b)
    tanks = [row for tier in FLOAT_TIERS for row in floats(skin,*tier)]
    volumes = np.array([(d['z1']-d['z0'])*(d['y1']-d['y0'])*2*d['x1'] for d in tanks])
    locations = np.array([[0.,d['y1'],(d['z0']+d['z1'])*.5] for d in tanks])
    ft = float(volumes.sum())
    fm = volumes@locations

    def change(ratio):
        u = ft*ratio
        bar = (base_W+u-base_M-.1*u)/(BALLAST_RHO-1.)
        total_v = V+u+bar
        total_m = base_W+u+bar
        float_y = fm[1]*ratio
        v_y = (v_moment[1]+float_y+bar*BALLAST_Y)/total_v
        m_y = (m_moment[1]+.1*float_y+BALLAST_RHO*bar*BALLAST_Y)/total_m
        return v_y-m_y

    print('Tanks available',ft,'vertical result at capacity',change(1.),'current delta',armor_only['mass_minus_buoyancy_m'])
    ratio = brentq(lambda x:change(x)-.44,
                   (base_M-base_W)/(.9*ft)+.001,1.0)
    floats_added = [buoyancy_part(b,row,ratio) for row in tanks]
    p = b.elements()
    preballast = as_report(rows(p,spec,[]))
    _,at,m,v = rows(p,spec,[])
    m_moment = m.astype(float)@at
    v_moment = v.astype(float)@at
    base_v = float(v.sum(dtype=float))
    bar = (preballast['volume_at_target_m3']-preballast['mass_t'])/(BALLAST_RHO-1.)
    slots = [b.next,b.next+1]
    b.next += 2
    for _ in range(5):
        total_v = base_v+bar
        total_m = preballast['mass_t']+BALLAST_RHO*bar
        # Solve the longitudinal and transverse mass/volume moment differences together.
        moment = (total_m*v_moment-total_v*m_moment)/(BALLAST_RHO*total_v-total_m)
        volumes = np.linalg.solve(np.array([[1.,1.],BALLAST_Z]),[bar,moment[2]])
        assert min(volumes)>0
        x = moment[0]/bar
        shift_x = float(x)
        for i,a,z in zip(slots,volumes,BALLAST_Z):
            b.parts[i] = ballast_part(b,i,a,[x,BALLAST_Y,z])
            b.added[i] = dict(group='Underwater hull',kind='trim ballast',grade=12500)
        final = as_report(rows(b.elements(),spec,[]))
        err = final['volume_at_target_m3']-final['mass_t']
        if abs(final['static_waterline_y_m'])<.001 and abs(err)<.005:
            break
        bar += err/(BALLAST_RHO-1.)
    print('Trim ratio',ratio,'ballast',volumes,'delta',final['mass_minus_buoyancy_m'])
    assert abs(final['static_waterline_y_m'])<.001 and abs(err)<.005
    assert abs(final['mass_minus_buoyancy_m'][0])<.005
    assert abs(final['mass_minus_buoyancy_m'][2])<.005
    assert final['mass_minus_buoyancy_m'][1]<-.40
    b.evidence['trim'] = dict(tanks=floats_added,ballast=slots,before=baseline,with_armor=armor_only,after=final,
                              capacity_m3=ft,ratio=ratio,ballast_lateral_m=shift_x)


def build():
    b,prior = compose()
    trim_ship(b)
    assert len(b.elements())<=LIMIT
    make_save(b)
    report = dict(input_sha256=digest(INPUT),sha256=digest(MODEL),parts=len(b.elements()),
                  changed=b.reason,added=b.added,extension=b.details['extension'],evidence=b.evidence)
    (D/'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(len(b.elements()),digest(MODEL),b.evidence['trim']['after'])


if __name__=='__main__':
    build()
