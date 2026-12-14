from pathlib import Path
from itertools import combinations
import sys

D = Path(__file__).resolve().parent
V37 = next(p for p in (D.parent/'Grozovoi_V37',D.parents[1]/'outputs/Grozovoi_V37')
           if (p/'build_v37.py').is_file())
sys.path.insert(0,str(V37))
from build_v37 import B, ET, N, digest, group_ids, np, read, sh, track_surfaces, write_json

SOURCE = B.SOURCE.with_name('Grozovoi_V37.na')
BASE = D/'input_marked_V37.na'
MODEL = D/'Grozovoi_V38.na'
ARCHIVE = V37/'Grozovoi_V37.na'
TITLE = 'Grozovoi V38 | Aft deck and transom seams'

# Native vertex pairs, top followed by the corresponding underside vertex.
PAIRS = {11639: ((0,2),(1,3),(4,6),(5,7)), 11644: ((2,0),(3,1),(6,4),(7,5)),
         11695: ((0,1),(2,3),(4,5),(6,7)), 11696: ((0,2),(1,3),(4,6),(5,7)),
         11753: ((0,1),(2,3),(4,5),(6,7)), 11754: ((0,2),(1,3),(4,6),(5,7)),
         11761: ((1,0),(3,2),(5,4),(7,6)), 11762: ((2,0),(3,1),(6,4),(7,5)),
         11763: ((0,1),(2,3),(4,5),(6,7)), 11764: ((1,0),(3,2),(5,4),(7,6))}
MARKS = set(PAIRS)-{11763,11764}

# Move the shared deck corners toward the inner edge of the fixed transom.
# The forward joints and all gun/anchor openings retain their saved points.
STERN_NODES = [([1.839,3.7185,-67.251],[1.8476,3.7245,-67.226]),
               ([2.7435,3.702,-67.128],[2.7435,3.708,-67.101]),
               ([4.116,3.6435,-66.807],[4.102,3.6515,-66.783]),
               ([5.4885,3.5625,-66.3525],[5.4675,3.569,-66.329]),
               ([5.541,3.558,-64.9995],[5.5155,3.5655,-64.9995])]
CENTER_NODES = [([-.021,3.648,-67.347],[0.,3.654,-67.318]),
                ([-.6225,3.6435,-67.3185],[-.6225,3.650,-67.2885]),
                ([.603,3.6435,-67.3185],[.603,3.650,-67.2885])]


def new_vertices(i, part):
    vertices,_ = N.mesh(part)
    out = vertices.copy()
    mapping = list(CENTER_NODES)
    for old,new in STERN_NODES:
        mapping.extend((np.array(old)*s,np.array(new)*s) for s in ([1,1,1],[-1,1,1]))
    for top, bottom in PAIRS[i]:
        for old, new in mapping:
            if np.linalg.norm(vertices[top]-old) < .000004:
                out[top] = new
                out[bottom] = out[top]-[0,.024,0]
                break
    return out


def write_vertices(part, points):
    local = ((points-B.xyz(part,'position'))@N.rotation(part.find('rotation')))/B.xyz(part,'scale')
    data = part.find('vertexData')
    for prefix, point in zip(N.PRE,local,strict=True):
        for axis,value in zip('xyz',point,strict=True):
            data.set(prefix+axis,N.fmt(value,8))


def local_hull(parts, groups):
    return [i for group in ('Stern Hull','Hull Midbody','Deck Edges') for i in groups[group]
            if parts[i].get('id') in ('0','701') and is_around_stern(parts[i])]


def is_around_stern(part):
    v,_ = N.mesh(part)
    lo,hi = v.min(0),v.max(0)
    return lo[2]<-57.9 and hi[2]>-68.5 and lo[1]<3.85 and hi[1]>3.36


def deck_faces(part, i):
    v, f = N.mesh(part)
    top = np.array([a for a,b in PAIRS[i]])
    triangles = v[f[np.isin(f,top).all(1)]]
    assert triangles.shape==(2,3,3)
    return triangles


def plane(p):
    return np.linalg.solve(np.c_[p[:,[0,2]],np.ones(3)],p[:,1])


def clip(poly, coeff, limit):
    if len(poly)<3:
        return poly
    values = poly@coeff[:2]+coeff[2]-limit
    inside = values<=0
    vertices = []
    for j in range(len(poly)):
        k = (j+1)%len(poly)
        if inside[j]:
            vertices.append(poly[j])
        if inside[j]!=inside[k]:
            f = values[j]/(values[j]-values[k])
            vertices.append(poly[j]+f*(poly[k]-poly[j]))
    return np.array(vertices).reshape(-1,2)


def near_coplanar_areas(parts, hull_ids):
    deck = {i:deck_faces(parts[i],i) for i in PAIRS}
    shell = {}
    for i in hull_ids:
        v,f = N.mesh(parts[i])
        t = v[f]
        normal = np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
        keep = (normal[:,1]>1e-8)&(normal[:,1]>.88*np.linalg.norm(normal,axis=1))
        shell[i] = t[keep]
    duels = {}
    for i, surfaces in deck.items():
        for j, adjacent in shell.items():
            square = 0.
            for a in surfaces:
                fa = sh.Polygon(a[:,[0,2]])
                for b in adjacent:
                    fb = sh.Polygon(b[:,[0,2]])
                    zone = fa.intersection(fb)
                    if zone.area<1e-10:
                        continue
                    coords = np.asarray(zone.exterior.coords)[:-1]
                    equal = plane(a)-plane(b)
                    kept = clip(clip(coords,equal,.001),-equal,.001)
                    if len(kept)>=3:
                        square += sh.Polygon(kept).area
            if square>1e-8:
                duels[f'{i}/{j}'] = square
    footprints = {i:sh.union_all(sh.polygons(f[:,:,[0,2]])) for i,f in deck.items()}
    overlap = {f'{i}/{j}':float(area) for i,j in combinations(footprints,2)
               if (area:=footprints[i].intersection(footprints[j]).area)>1e-9}
    return duels,overlap


def rail_foot_check(ship, parts):
    groups = group_ids(ship)
    result = {}
    for run in B.decks(parts,groups):
        if run.get('span',[None])[0]!=-66.5:
            continue
        _,t,_ = track_surfaces(run,parts,groups)
        extra = B.triangles(parts,local_hull(parts,groups))[:,:,[1,0,2]]
        surface = np.concatenate([t,extra])
        for i in run['ids'][:2]:
            p = parts[i]
            local = B.PREFABS[p.get('id')][0]
            foot = B.world(p,local[np.abs(local[:,1])<1e-5])
            h = B.exterior(foot[:,[0,2]],surface,1.)-foot[:,1]
            result[i] = {'lower_m':float(h.min()),'upper_m':float(h.max()),'unsupported':int((~np.isfinite(h)).sum())}
    return result


def seam_distances(old, new):
    preserved = []
    prior = {i:N.mesh(old[i])[0] for i in PAIRS}
    final = {i:N.mesh(new[i])[0] for i in PAIRS}
    for i,j in combinations(PAIRS,2):
        a,b = np.nonzero(np.linalg.norm(prior[i][:,None]-prior[j],axis=2)<.00001)
        preserved.extend(np.linalg.norm(final[i][a]-final[j][b],axis=1))
    for i,j in ((11639,11644),(11695,11761),(11696,11762),(11695,11753),(11696,11754),
                (11639,11763),(11644,11764)):
        corners = np.linalg.norm(final[i][:,None]-final[j],axis=2)
        assert np.count_nonzero(corners<.001)>=4,(i,j)
    assert len(preserved)>20 and max(preserved)<.001
    return float(max(preserved)),len(preserved)


def build():
    assert digest(SOURCE)==digest(BASE)
    root,ship,parts = read(BASE)
    groups = group_ids(ship)
    _,_,colors = read(ARCHIVE)
    marked = {i for i,p in parts.items() if p.find('color').get('hex').upper()=='FF0000'}
    assert marked==MARKS and set(PAIRS)<=set(groups['Deck'])
    for i in PAIRS:
        part = parts[i]
        original = N.mesh(part)[0]
        revised = new_vertices(i,part)
        assert np.linalg.norm(revised-original,axis=1).max()>.005,i
        write_vertices(part,revised)
        if i in marked:
            a,b = part.find('color'),colors[i].find('color')
            a.attrib.clear()
            a.attrib.update(b.attrib)
    ship.set('description',TITLE)
    ET.ElementTree(root).write(MODEL, encoding='utf-8',xml_declaration=True)


def verify():
    aroot,a,old = read(BASE)
    zroot,z,new = read(MODEL)
    groups = group_ids(a)
    assert group_ids(z)==groups and list(old)==list(new)
    assert [ET.tostring(p) for p in aroot if p.tag!='ship']==[ET.tostring(p) for p in zroot if p.tag!='ship']
    assert [ET.tostring(p) for p in a if p.tag!='part']==[ET.tostring(p) for p in z if p.tag!='part']
    for i in old:
        if i not in PAIRS:
            assert ET.tostring(old[i])==ET.tostring(new[i]),i
    hulls = [N.mesh(p)[0] for p in new.values() if p.get('id')=='701']
    assert all(v[:4,2].mean()>v[4:,2].mean() and
               np.cross(v[N.F[:2,1]]-v[N.F[:2,0]],v[N.F[:2,2]]-v[N.F[:2,0]])[:,2].sum()>0 for v in hulls)
    lids = local_hull(old,groups)
    pre,pre_decks = near_coplanar_areas(old,lids)
    post,post_decks = near_coplanar_areas(new,lids)
    assert not post_decks and sum(post.values()) < .02*sum(pre.values())
    print('near-coplanar projected area before/after',sum(pre.values()),sum(post.values()),flush=True)
    seam_max,seam_pairs = seam_distances(old,new)
    f0,f1 = rail_foot_check(a,old),rail_foot_check(z,new)
    assert all(not f['unsupported'] and f['lower_m']>=min(f0[i]['lower_m']-.006,.005) for i,f in f1.items())
    print('rail feet before',f0,'after',f1,flush=True)
    p0,p1 = B.report(old),B.report(new)
    print('displacement before/after',p0['mass_t'],p1['mass_t'],'waterline',p1['static_waterline_y_m'],flush=True)
    data = {'input_sha256':digest(BASE),'sha256':digest(MODEL),'part_count':len(new),
            'marked_parts':sorted(MARKS),'modified_parts':sorted(PAIRS),'verified_701_forward':len(hulls),
            'near_coplanar_area_m2_before':pre,'near_coplanar_area_m2_after':post,
            'max_shared_corner_seam_m':seam_max,'shared_corners_checked':seam_pairs,
            'deck_projection_overlap_m2_before':pre_decks,'deck_projection_overlap_m2_after':post_decks,
            'rail_foot_before':f0,'rail_foot_after':f1,'mass_t_before':p0['mass_t'],
            'mass_t_after':p1['mass_t'],'static_waterline_y_m':p1['static_waterline_y_m'],'game_load_checked':False}
    write_json(D/'Verification.json',data)


if __name__=='__main__':
    build()
    verify()
