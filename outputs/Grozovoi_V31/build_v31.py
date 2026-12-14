from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent/'Grozovoi_V30'))
from build_v30 import R, S, V, N, ET, json, np
from build_v29 import A
from survey_v28 import T, meta, GROUP
from funnels_v28 import RAKE, SLOPE, round_rod

BASE = D/'input_live_V30.na'
LIVE = T.PETRO.with_name('Grozovoi_V30.na')
MODEL = D/'Grozovoi_V31.na'
DESCRIPTION = 'Grozovoi V31 | Petro-style funnel crown bracing'
REF = T.PETRO
HUB_IDS = (32288, 32289, 32290, 32291, 32298, 32299, 32300, 32313)
SPOKE_IDS = (32272, 32274, 32275, 32286, 32287, 32292, 32293, 32294,
             32295, 32297, 32301, 32302, 32312, 32314, 32315, 32316)
FOOT_IDS = (32273, 32224, 32225, 32284, 32282, 32325, 32326, 32223,
            32226, 32227, 32296, 32303, 32339, 32317, 32335, 32330)


def rod_ends(part):
    points, _ = N.mesh(part)
    assert part.get('id') == '0' and points.shape == (48,3)
    return np.array((points[:24].mean(0),points[24:].mean(0)))


def local(world, axis):
    u = world[...,2]+RAKE*(world[...,1]-6.)-axis
    return np.stack([world[...,0],world[...,1]-SLOPE*u,u],axis=-1)


def world(point, axis):
    x,h,u = point
    y = h+SLOPE*u
    return np.array([x,y,axis+u-RAKE*(y-6.)])


def shell_hits(shell, h, center, direction):
    start = np.array([center[0],h,center[1]])
    ray = np.array([direction[0],0.,direction[1]])
    depth = N.ray_hits(start,ray,shell)
    hits = depth[np.r_[True,np.diff(depth)>1e-5]] if len(depth) else depth
    # Intermediate hits can be shared walls of adjoining shell sectors.
    assert len(hits)>=2 and .026 < hits[-1]-hits[0] < .30, (h,center,direction,hits)
    return hits[[0,-1]]


def radial_reference(parts):
    edges = np.array([rod_ends(parts[i]) for i in HUB_IDS])
    center = edges.reshape(-1,3).mean(0)
    assert abs(center[0]) < 1e-5
    # Average duplicate vertices of the existing eight connected ring edges.
    nodes = edges.reshape(-1,3)
    distance = np.linalg.norm(nodes[:,None]-nodes[None],axis=-1)
    assert np.all(np.sum(distance < .001,axis=1)==2)
    shared = np.array([nodes[ids<.001].mean(0) for ids in distance]).reshape(edges.shape)
    pairs = []
    for i,j in zip(SPOKE_IDS,FOOT_IDS):
        spoke = rod_ends(parts[i])
        a,b = spoke[np.argsort(np.linalg.norm(spoke-center,axis=1))]
        foot = rod_ends(parts[j])
        k = int(np.argmin(np.linalg.norm(foot-b,axis=1)))
        assert np.linalg.norm(foot[k]-b) < .001, (i,j)
        d = shared[:,1]-shared[:,0]
        t = np.clip(np.sum((a-shared[:,0])*d,axis=1)/np.sum(d*d,axis=1),0,1)
        gap = np.linalg.norm(a-(shared[:,0]+t[:,None]*d),axis=1)
        e = int(np.argmin(gap))
        assert gap[e]<.004,(i,gap[e])
        pairs.append((e,float(t[e]),b,foot[1-k]))
    dims = [float(parts[k].find('data').get('frontWidth')) for k in HUB_IDS]
    spokes = [float(parts[k].find('data').get('frontWidth')) for k in SPOKE_IDS+FOOT_IDS]
    assert np.ptp(dims)<.0001 and np.ptp(spokes)<.0001
    assert all(parts[i].find('color').get('hex')=='101010' for i in HUB_IDS+SPOKE_IDS+FOOT_IDS)
    return center,shared,pairs,dims[0]/2.,spokes[0]/2.


def fit_seat(elbow, axis, shell, h, center, direction, radius):
    for height in (h,h+.020,h+.040,h+.055,h-.020):
        inner,outer = shell_hits(shell,height,center,direction)
        for fraction in (.50,.44,.38,.32,.26,.20):
            x,u = center+direction*(inner+fraction*(outer-inner))
            end = world([x,height,u],axis)
            probe = N.make_round_hull(0,elbow,radius,end,radius,color='101010',decimals=8)
            v,_ = N.mesh(probe)
            ring = min(v.reshape(2,24,3),key=lambda q:np.linalg.norm(q.mean(0)-end))
            dep = []
            for q in local(ring,axis):
                delta = q[[0,2]]-center
                dist = np.linalg.norm(delta)
                a,b = shell_hits(shell,q[1],center,delta/dist)
                dep.append((dist-a,b-dist))
            dep = np.array(dep)
            if dep[:,1].min()>.005 and dep[:,0].max()>.012 and dep[:,0].min()>-.010:
                return end
    raise ValueError(('No cowl seat',center,direction,dep.min(0),dep.max(0)))

def install_crown(s, key, installed, saved, ref):
    axis = installed['cowl_axis_at_y6']
    src = local(V.source(key).reshape(-1,3), axis)
    lip = src[src[:,1] > src[:,1].max()-.012]
    assert len(np.unique(lip,axis=0)) >= 30
    lr = lip[:,[0,2]]
    center2 = (lr.min(0)+lr.max(0))*.5
    shell = local(V.cat(saved, installed['funnel_wall_ids']),axis)
    lip_level = min(float(np.median(lip[:,1])),float(shell[:,:,1].max()))
    band = np.array([lip_level-.050,lip_level-.128,lip_level-.209])
    hub_h, elbow_h, seat_h = band
    ref_center, ref_hub, ref_spokes, hub_radius, rod_radius = ref

    def plan(pt):
        raw = pt-ref_center
        return np.stack([raw[...,0],raw[...,2]+RAKE*raw[...,1]],axis=-1)

    tips = plan(np.array([r[3] for r in ref_spokes]))
    ratio = np.ptp(lr,axis=0)/np.ptp(tips,axis=0)
    hub2 = center2+ratio*plan(ref_hub)

    def target(p,h):
        return world([p[0],h,p[1]],axis)

    def part(a,b,r,role):
        return round_rod(s,a,b,r,'101010',role)

    hub = []
    for a,b in hub2:
        hub.append(part(target(a,hub_h),target(b,hub_h),hub_radius,'Petro-type octagonal funnel hub'))
    spokes = []
    for j,(edge,t,ref_elbow,ref_seat) in enumerate(ref_spokes):
        q = tips[j]*ratio
        direction = q/np.linalg.norm(q)
        inner_top,_ = shell_hits(shell,elbow_h,center2,direction)
        setback = float(np.dot((plan(ref_seat)-plan(ref_elbow))*ratio,direction))
        assert .10<setback<.33,(j,setback)
        elbow = target(center2+direction*(inner_top-setback),elbow_h)
        seat = fit_seat(elbow,axis,shell,seat_h,center2,direction,rod_radius)
        root = target(hub2[edge,0]*(1-t)+hub2[edge,1]*t,hub_h)
        bar = part(root,elbow,rod_radius,'Radial funnel brace')
        support = part(elbow,seat,rod_radius,'Angled funnel brace seat within the cowl wall')
        spokes.append({'radial':bar,'seat':support,'hub_edge':hub[edge],'hub_fraction':t,
                       'petro_radial':SPOKE_IDS[j],'petro_seat':FOOT_IDS[j]})

    return {'source_component':key,'base_wall_ids':installed['funnel_wall_ids'],
            'base_baffle_ids':installed['baffles'],'base_floor_ids':installed['recess_floor'],
            'axis':axis,'obj_lip_bounds_xu':[lr.min(0).tolist(),lr.max(0).tolist()],
            'obj_lip_height_range_m':[float(lip[:,1].min()),float(lip[:,1].max())],
            'position_xu':center2.tolist(),'levels':band.tolist(),'lip_level':lip_level,
            'old_bars':installed['bars'],'hub':hub,'radials':spokes}


def build():
    latest = json.loads((D.parent/'Grozovoi_V30'/'Installation.json').read_text('utf-8'))
    assert S.digest(BASE)==S.digest(LIVE)==latest['sha256']
    assert S.digest(A.OBJ)==A.SOURCE_HASH
    _,before,groups = R.read(BASE)
    _,petro,_ = R.read(REF)
    stock = radial_reference(petro)
    v28 = json.loads((D.parent/'Grozovoi_V28'/'Build.json').read_text('utf-8'))
    crowns = v28['funnels']['fittings']
    S.INPUT,S.OUT,S.MODEL = BASE,D,MODEL
    s = S.Ship()
    results = {}
    for key,installed in crowns.items():
        assert all(before[i].get('id')=='0' and i in groups[GROUP] for i in installed['bars'])
        for i in installed['bars']:
            s.remove(i,'Replace earlier funnel top rods with connected radial bracing')
        results[key] = install_crown(s,key,installed,before,stock)
        print(key,len(results[key]['hub']),len(results[key]['radials']),flush=True)

    group = next(g for g in s.ship.findall('./partGroups/group') if g.get('name')==GROUP)
    group.set('ids',','.join(map(str,s.groups[GROUP])))
    assert int(group.get('primary')) in s.groups[GROUP]
    for i in reversed(list(s.added)):
        part = s.parts[i]
        s.ship.remove(part)
        s.ship.insert(0,part)
    s.ship.set('description',DESCRIPTION)
    ET.indent(s.root,space='  ')
    ET.ElementTree(s.root).write(MODEL,encoding='utf-8',xml_declaration=True)
    info = {'input_path':str(LIVE),'input_sha256':S.digest(BASE),'sha256':S.digest(MODEL),
            'obj_path':str(A.OBJ),'obj_sha256':A.SOURCE_HASH,'obj_scale':15,
            'petro_path':str(REF),'petro_sha256':S.digest(REF),'petro_hub':HUB_IDS,
            'petro_radials':SPOKE_IDS,'petro_seats':FOOT_IDS,'before_parts':len(before),
            'parts':len(s.parts),'removed':sorted(s.removed),'added':sorted(s.added),'crowns':results}
    (D/'Build.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
    print(len(before),len(s.parts),flush=True)


if __name__=='__main__':
    build()





