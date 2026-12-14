from pathlib import Path
import sys

D = Path(__file__).resolve().parent
V36 = next(p for p in (D.parent/'Grozovoi_V36',D.parents[1]/'outputs/Grozovoi_V36')
           if (p/'build_v36.py').exists())
sys.path.insert(0,str(V36))
import build_v36 as B
from build_v36 import ET, N, np, sh, json, digest, xyz, read, write_json
from scipy.optimize import linprog, minimize

SOURCE = B.SOURCE.with_name('Grozovoi_V36.na')
SNAPSHOT = D/'input_marked_V36.na'
MODEL = D/'Grozovoi_V37.na'
ARCHIVE = V36/'Grozovoi_V36.na'
TITLE = 'Grozovoi V37 | Rails seated on the outer cap'
PROFILE = 15373
OPPOSITE = 15362


def group_ids(ship):
    return {g.get('name'):list(map(int,g.get('ids').split(','))) for g in ship.findall('partGroups/group')}


def top_faces(tris):
    n = np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    return tris[n[:,1]>.30*np.linalg.norm(n,axis=1)]


def track_surfaces(run, parts, groups):
    deck = B.triangles(parts, run['floor'])
    rim_ids = [i for i in groups['Deck Edges'] if parts[i].get('id')=='701' and
               parts[i].find('color').get('hex') in ('788994','535F67','17202B')] if run['support']=='Deck Edges' else []
    if not rim_ids:
        return B.outline(deck), deck[:,:,[1,0,2]], []
    # The port counterpart of cap 7844 is present as ungrouped instance 8.
    port,_ = N.mesh(parts[8])
    starboard,_ = N.mesh(parts[7844])
    mirrored = starboard*[-1,1,1]
    assert np.linalg.norm(port[:,None]-mirrored,axis=-1).min(1).max()<.00005
    rim_ids.append(8)
    rim = B.triangles(parts,rim_ids)
    return B.outline(np.concatenate([deck,top_faces(rim)])), np.concatenate([deck,rim])[:,:,[1,0,2]], rim_ids


def edge_x(polygon, z, sign):
    lines = sh.linestrings(np.stack([np.c_[np.full(len(z),-20.),z],np.c_[np.full(len(z),20.),z]],axis=1))
    extent = sh.bounds(sh.intersection(polygon,lines))
    return extent[:,2] if sign>0 else -extent[:,0]


def distances(polygon, xz):
    points = sh.points(xz)
    return sh.distance(points,polygon.boundary)*np.where(sh.covers(polygon,points),1,-1)


def fit_xz(run, old, polygon, inset, locked, extra=.0):
    side = run['side']
    z = old[:,2].copy()
    n = len(z)
    seam_z = sh.get_coordinates(polygon.boundary)[:,1]
    blocks, positions = [], []
    for j,(lo,hi) in enumerate(zip(z,z[1:])):
        critical = seam_z[(seam_z>lo)&(seam_z<hi)]
        coords = np.unique(np.clip(np.r_[np.linspace(lo,hi,max(6,int(np.ceil((hi-lo)/.05))+1)),
                                      critical-.0003,critical+.0003],lo,hi))
        f = (coords-lo)/(hi-lo)
        m = np.zeros((len(f),n))
        m[:,j],m[:,j+1] = 1-f,f
        if j==0 and len(locked)==2:
            # The user sample and its mirrored counterpart set both end posts.
            continue
        blocks.append(m)
        positions.append(coords)
    matrix = np.vstack(blocks)
    stations = np.concatenate(positions)
    chord_weights = np.diff(z)
    aim = -np.maximum(np.r_[0,chord_weights]+np.r_[chord_weights,0],.12)
    bounds = np.c_[old[:,0]*side-.013,old[:,0]*side+.44]
    for j,p in locked.items():
        bounds[j] = side*p[0]
    for shrink in (0.,.003,.006):
        safe = polygon.buffer(-(inset+extra-shrink),quad_segs=8)
        envelope = edge_x(safe,stations,side)
        if not np.isfinite(envelope).all():
            continue
        for post,node in locked.items():
            at = np.abs(stations-node[2])<.055
            envelope[at] = np.maximum(envelope[at],side*node[0]-.028*np.abs(stations[at]-node[2]))
        result = linprog(aim,A_ub=matrix,b_ub=envelope,bounds=bounds,method='highs')
        if result.success:
            return np.c_[side*result.x,z]
    raise ValueError(('Unable to align rail sections with the outer cap',run['label'],extra))


def fit_heights(run, path, deck, parts, depth, locked):
    h = B.exterior(path,deck,1.)
    assert np.isfinite(h).all(),run['label']
    nominal = h-depth
    for j,v in locked.items():
        nominal[j] = v[1]
    rows, top = [], []
    for j,(i,a,b) in enumerate(zip(run['ids'],path,path[1:])):
        if j==0 and len(locked)==2:
            continue
        f,q = B.foot_profile(parts[i],a,b)
        y = B.exterior(q,deck,1.)
        if not np.isfinite(y).all():
            return None
        coeff = np.zeros((len(f),len(path)))
        coeff[:,j],coeff[:,j+1] = 1-f,f
        rows.append(coeff)
        top.extend(y)
    matrix, top = np.vstack(rows), np.array(top)
    spaces = np.linalg.norm(np.diff(path,axis=0),axis=1)
    curvature = np.diff(np.diff(np.eye(len(path)),axis=0)/spaces[:,None],axis=0)
    bounds = [(v[1],v[1]) if (v:=locked.get(j)) is not None else (hov-.075,hov+.018) for j,hov in enumerate(h)]
    for low,high,grade in ((.005,.048,.028),(.003,.060,.029),(.002,.070,.030)):
        coeff = np.vstack([matrix,-matrix,curvature,-curvature])
        lower = np.r_[top-high,low-top,np.full(2*len(curvature),-grade)]
        result = minimize(lambda q:np.sum((q-nominal)**2),nominal,
                          jac=lambda q:2*(q-nominal),method='SLSQP',bounds=bounds,
                          constraints={'type':'ineq','fun':lambda q:coeff@q-lower,'jac':lambda q:coeff},
                          options={'maxiter':150,'ftol':1e-11})
        if result.success and (coeff@result.x>=lower-1e-7).all():
            return result.x
    return None


def load_run_inputs():
    root, ship, parts = read(SNAPSHOT)
    _, _, archived = read(ARCHIVE)
    groups = group_ids(ship)
    runs = list(B.decks(parts,groups))
    return root, ship, parts, archived, groups, [r for r in runs if 'side' in r]


def build():
    assert digest(SOURCE)==digest(SNAPSHOT)
    root, ship, parts, archived, groups, runs = load_run_inputs()
    sample = parts[PROFILE]
    assert sample.find('color').get('hex')=='FF0000' and sample.get('id')=='803'
    main = next(r for r in runs if PROFILE in r['ids'])
    poly, t, _ = track_surfaces(main,parts,groups)
    anchors = np.array([B.end_profiles(sample,k)[0] for k in (-1,1)])
    red_axis = np.linspace(*anchors,81)
    inset = float(np.median(distances(poly,red_axis[:,[0,2]])))
    depth = float(np.median(B.exterior(red_axis[:,[0,2]],t,1.)-red_axis[:,1]))
    offset = float(xyz(sample,'position')[0]-xyz(archived[PROFILE],'position')[0])
    assert .020 < inset < .036 and .011 < depth < .025 and .105 < offset < .14
    assert main['ids'][0]==PROFILE
    changes = []
    for run in runs:
        p,deck,rim_ids = track_surfaces(run,parts,groups)
        old = B.profiles(run,archived)
        fixed = {j:node.copy() for j,node in enumerate(anchors*[run['side'],1,1])} if run['ids'][0] in (PROFILE,OPPOSITE) else {}
        adopted = None
        for extra in (0.,.004,.009,.015,.026):
            try:
                xy = fit_xz(run,old,p,inset,fixed,extra)
            except ValueError:
                continue
            height = fit_heights(run,xy,deck,parts,depth,fixed)
            if height is not None:
                adopted = np.c_[xy[:,0],height,xy[:,1]]
                break
        if adopted is None:
            raise ValueError(('Rail feet do not match the outer cap height',run['label']))
        for j,i in enumerate(run['ids']):
            if i!=PROFILE:
                B.place(parts[i],*adopted[j:j+2])
        ds = B.edge_gaps(p,adopted)
        ds0 = B.edge_gaps(p,old)
        motion = np.linalg.norm((adopted-old)[:,[0,2]],axis=1)
        print(run['label'], 'edge before after',np.quantile(ds0,[.5,.95,1]).round(4),
              np.quantile(ds,[.5,.95,1]).round(4),'max move',motion.max(),'additional inset',extra,flush=True)
        changes.append({'name':run['label'],'ids':run['ids'],'rim_ids':rim_ids,
                        'edge_inset_m_before':np.quantile(ds0,[.5,.95,1]).tolist(),
                        'edge_inset_m_after':np.quantile(ds,[.5,.95,1]).tolist()})
    sample.find('color').set('hex',archived[PROFILE].find('color').get('hex'))
    ship.set('description',TITLE)
    ET.ElementTree(root).write(MODEL, encoding='utf-8',xml_declaration=True)
    return changes, {'id':PROFILE,'mirrored_id':OPPOSITE,'manual_x_shift_m':offset,
                     'outer_cap_axis_inset_m':inset,'median_foot_depth_m':depth}


def verify(changes, sample):
    root, base_ship, base, archived, groups, runs = load_run_inputs()
    output, ship, parts = read(MODEL)
    assert tuple(base)==tuple(parts) and groups==group_ids(ship)
    assert root.attrib==output.attrib
    assert [ET.tostring(p) for p in root if p.tag!='ship']==[ET.tostring(p) for p in output if p.tag!='ship']
    assert [ET.tostring(p) for p in base_ship if p.tag!='part']==[ET.tostring(p) for p in ship if p.tag!='part']
    affected = {i for r in runs for i in r['ids']}
    for i,p in parts.items():
        source = base[i]
        if i not in affected:
            assert ET.tostring(source)==ET.tostring(p),i
            continue
        assert p.attrib==source.attrib
        for a,b in zip(source,p,strict=True):
            if a.tag not in ('position','rotation','scale','color'):
                assert ET.tostring(a)==ET.tostring(b),i
            if a.tag in ('position','rotation','scale') and i==PROFILE:
                assert ET.tostring(a)==ET.tostring(b),i
            if a.tag=='color':
                assert b.get('hex')==(archived[i].find('color').get('hex') if i==PROFILE else a.get('hex'))
    actual_moved = sum(np.linalg.norm(xyz(parts[i],'position')-xyz(base[i],'position'))>.0002 for i in affected)
    assert actual_moved>=44

    with np.load(B.P/'Grozovoi_V32/Native_Meshes.npz') as raw:
        stock = {k[1:]:(raw[k],raw['f'+k[1:]]) for k in raw.files if k.startswith('v')}
    obstacles = []
    for i,p in parts.items():
        if i not in affected and (p.get('id') in ('0','701') or p.get('id') in stock):
            v,f = B.world_mesh(p,stock)
            obstacles.append((i,v.min(0),v.max(0),v[f]))
    for run, record in zip(runs,changes,strict=True):
        poly,deck,supports = track_surfaces(run,parts,groups)
        nodes = B.profiles(run,parts)
        assert np.quantile(distances(poly,np.concatenate(list(B.points_on_segments(nodes[:,[0,2]],.06)))),.95)<.055
        ends = np.array([[B.end_profiles(parts[i],s) for s in (-1,1)] for i in run['ids']])
        gaps = np.linalg.norm(ends[:-1,1]-ends[1:,0],axis=-1)
        depths, hits = [], []
        for i in run['ids']:
            p = parts[i]
            v,f = B.world_mesh(p,B.PREFABS)
            ft = v[np.abs(B.PREFABS[p.get('id')][0][:,1])<1.e-5]
            d = B.exterior(ft[:,[0,2]],deck,1.)-ft[:,1]
            assert np.isfinite(d).all(),i
            if i in (PROFILE,OPPOSITE):
                assert (d>.005).mean()>.90
            else:
                assert .001<d.min()<=d.max()<.072,(i,d.min(),d.max())
                depths.extend(d.tolist())
            contacts = B.nearby_visible_hits((v,f),deck,obstacles,set(run['floor'])|set(supports))
            hits.extend((i,*a) for a in contacts)
        assert gaps[:,0].max()<.00003 and gaps[:,-1].max()<.040,(run['label'],gaps.max(0))
        assert not hits,(run['label'],hits)
        print('verified',run['label'],'shoe range',np.round([min(depths),max(depths)],5),
              'joint tip',gaps[:,-1].max(),'obstructions',hits,flush=True)
        record.update(foot_depth_m_range=[min(depths),max(depths)],connected_post_tip_gap_m=float(gaps[:,-1].max()),
                      visible_intersections=hits)
    before, after = B.report(base), B.report(parts)
    assert abs(after['mass_t']-before['mass_t'])<.005 and abs(after['waterline_difference_m'])<.00025
    shell = [N.mesh(p)[0] for p in parts.values() if p.get('id')=='701']
    assert all(v[:4,2].mean()>v[4:,2].mean() and
               np.cross(v[N.F[:2,1]]-v[N.F[:2,0]],v[N.F[:2,2]]-v[N.F[:2,0]])[:,2].sum()>0 for v in shell)
    audit = {'sha256':digest(MODEL),'input_sha256':digest(SNAPSHOT),'previous_release_sha256':digest(ARCHIVE),
             'parts':len(parts),'sample':sample,'original_native_rails_repositioned':int(actual_moved),
             'fit_rails':len(affected),'verified_701_forward':len(shell),'physics':after,'runs':changes,
             'game_load_checked':False}
    write_json(D/'Verification.json',audit)
    return audit


if __name__=='__main__':
    verify(*build())
