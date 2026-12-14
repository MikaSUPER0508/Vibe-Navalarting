from collections import defaultdict
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

from build import D, F, JAC, JAC_SIGN, ORDERS, PAINT, SKILL_SCRIPTS, SOURCE, native, normals, serialize, sha, unit
from survey import load_obj
from build import outward_faces
from verify import f32_world
from preview import np
from scipy.optimize import linprog
from shapely import Polygon, constrained_delaunay_triangles

BASELINE = D.parents[1]/'outputs/GW96_Hull/GW96_Hull.na'
OUT = D.parents[1]/'outputs/GW96_Hull_Solid'
MODEL = OUT/'GW96_Hull_Solid.na'
MAPPING = D/'build.json'
if (D/'GW96_Hull.na').is_file() and (D/'native_geometry.py').is_file():
    BASELINE = D/'GW96_Hull.na'
    OUT = D/'output'
    MODEL = OUT/'GW96_Hull_Solid.na'
INNER_RATIO = .0014


def face_keys(tri):
    return {tuple(sorted(int(x) for x in row)) for row in tri}


def process_input():
    info = json.loads(MAPPING.read_text(encoding='utf-8'))
    assert info['model_sha256'] == sha(BASELINE) and info['source_sha256'] == sha(SOURCE)
    tree = ET.parse(BASELINE)
    ship = tree.getroot().find('ship')
    parts = {int(p.get('instanceId')):p for p in ship.findall('part')}
    assert set(parts)=={r['id'] for r in info['records']}
    return tree,ship,parts,info


def exterior_data(parts, records):
    result = []
    for record in records:
        part = parts[record['id']]
        v = f32_world(part)
        f = F[record['outer_triangles']]
        result.append((part,v,f,record['order']))
    return result


def center_for(triangles):
    n = unit(normals(triangles))
    support = np.sum(n*triangles[:,0],axis=1)
    solve = linprog([0,0,0,-1],A_ub=np.c_[n,np.ones(len(n))],b_ub=support,
                    bounds=[(0,0),(None,None),(None,None),(None,None)],method='highs')
    if not solve.success or solve.x[-1]<.26:
        raise ValueError('Hull does not admit the planned solid decomposition')
    return solve.x[:3],solve.x[-1]


def open_loops(polys, incidence):
    unpaired = {p for p,v in incidence.items() if len(v)==1}
    successor = {a:b for p in polys for a,b in zip(p,p[1:]+p[:1]) if tuple(sorted((a,b))) in unpaired}
    assert len(successor)==len(unpaired)==len(set(successor.values()))
    loops=[]
    while successor:
        start = next(iter(successor))
        item = start
        loop=[]
        while item in successor:
            loop.append(item)
            item=successor.pop(item)
        assert item==start
        loops.append(loop)
    return sorted(loops,key=len,reverse=True)


def closure_panels(vertices, polygons, incidence, center):
    result = []
    records = []
    for loop in open_loops(polygons,incidence):
        q = vertices[loop]
        cap = q
        if len(loop)==16 and q[:,1].min()>8:
            # The two aft side runs return along identical lines. Their union
            # leaves the opening only between the -70 m rim and the forward edge.
            cap = q[q[:,2]>-70.001]
        d = cap-center
        plane = d[:,[0,2]] / d[:,1,None]
        boundary = Polygon(plane)
        assert boundary.is_valid and boundary.area>0
        for tri in constrained_delaunay_triangles(boundary).geoms:
            uv = np.array(tri.exterior.coords)[:-1]
            i = [int(np.argmin(np.linalg.norm(plane-p,axis=1))) for p in uv]
            assert np.linalg.norm(plane[i]-uv,axis=1).max()<1e-9
            pts = cap[i]
            if normals(pts) @ (pts.mean(0)-center) < 0:
                pts = pts[[0,2,1]]
            result.append(pts)
        records.append({'boundary_xyz_m':q.tolist(),'closure_vertices':len(cap),'projected_area':boundary.area})
    return result,records


def candidate(basis, exterior):
    all_choices = basis[ORDERS]
    tri_normal = normals(all_choices[:,F])
    cap = unit(tri_normal[:,:2].sum(1))[:,2]
    delta = all_choices[:,:4,2].mean(1)-all_choices[:,4:,2].mean(1)
    scores = cap + .001*np.minimum(delta,20)
    compatible=(cap>1e-7) & (delta>1e-6) & (np.linalg.norm(tri_normal,axis=2).min(1)>1e-14)
    for index in np.argsort(-scores):
        if not compatible[index]:
            continue
        permutation = ORDERS[index]
        triangles = permutation[F]
        is_outer = [i for i,f in enumerate(triangles) if set(f)<=exterior[0]]
        if face_keys(triangles[is_outer])!=exterior[1]:
            continue
        v = all_choices[index]
        if native.volume(v,F)>1e-10 and (np.linalg.det(JAC@v)*JAC_SIGN).min()>0:
            return v,is_outer
    return None


def replace_panel(v, f, old_order, center):
    q = v.copy()
    outer = set(f.ravel())
    for j in outer:
        k = old_order.index(old_order[j]^4)
        q[k] = center + (v[j]-center)*INNER_RATIO
    return candidate(q,(outer,face_keys(f)))


def triangular_solid(tri, center):
    for s in range(3):
        a,b,c = np.roll(tri,-s,axis=0)
        ext = np.array([a,(a+b)*.5,c,b])
        basis = np.r_[ext,center + (ext-center)*INNER_RATIO]
        f = np.array([[0,1,2],[2,1,3]])
        cand = candidate(basis,(set(range(4)),face_keys(f)))
        if cand:
            return cand
    raise ValueError(f'Cannot orient closure triangle {tri.tolist()}')


def attach_group(ship, name, ids):
    group = ship.find('partGroups')
    ET.SubElement(group,'group',name=name,hotkey=str(len(group)+1),primary=str(ids[0]),ids=','.join(map(str,ids)))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    tree,ship,parts,info = process_input()
    source = exterior_data(parts,info['records'])
    triangles = np.concatenate([v[f] for _,v,f,_ in source])
    center, clearance = center_for(triangles)
    print('center',center,'clearance',clearance,flush=True)
    obj_v, obj_f = load_obj(SOURCE)
    obj_v = np.array(obj_v)
    polygons, incidence = outward_faces(obj_v,obj_f)
    closure,opening_records = closure_panels(obj_v,polygons,incidence,center)
    closure = np.array(closure)
    surface_clearance = np.sum(unit(normals(closure))*(closure[:,0]-center),axis=1).min()
    print('closure panels',len(closure),'clearance',surface_clearance,flush=True)
    new = []
    failed = []
    for part,v,f,order in source:
        result = replace_panel(v,f,order,center)
        if result is None:
            failed.append((int(part.get('instanceId')),v[f].tolist(),native.volume(v,F)))
            continue
        new.append((part,result))
    if failed:
        raise ValueError(f'Invalid solids ({len(failed)}): {failed[:15]}')
    extra = []
    for t in closure:
        extra.append((triangular_solid(t,center),PAINT['Deck and aft platforms']))
    diameter = np.array([.048,.051,.51])
    core = np.array([[x,y,z] for z in [1,-1] for y in [1,-1] for x in [1,-1]])*(diameter*.5)+center
    assert native.volume(core,F)>0
    radius=np.linalg.norm(core-center,axis=1).max()
    assert radius<min(clearance,surface_clearance)
    inner = center+(triangles.reshape(-1,3)-center)*INNER_RATIO
    assert (abs(inner-center)<diameter*.5).all()
    extra.append(((core,[]),'65727B'))
    rows=[]
    for part,(v,faces) in new:
        i=int(part.get('instanceId'))
        edit=serialize(i,v,part.find('color').get('hex'))
        for key in ('vertexData','position','rotation','scale'):
            item=part.find(key)
            item.attrib.clear()
            item.attrib.update(edit.find(key).attrib)
        rows.append({'id':i,'source_part':i,'outer_triangles':faces,'expected_world':v.tolist()})
    group_ids = []
    for k,((v,faces),color) in enumerate(extra, max(parts)+1):
        part=serialize(k,v,color)
        ship.insert(list(ship).index(ship.find('partGroups')),part)
        group_ids.append(k)
        rows.append({'id':k,'closure':bool(faces),'center_core':not faces,
                     'outer_triangles':faces,'expected_world':v.tolist()})
    attach_group(ship,'Solid hull closures',group_ids)
    assert len(rows)==len(ship.findall('part'))<=1200
    ship.set('description','GW96 | Solid native hull | +Z bow | gw96hull.obj')
    ET.indent(tree)
    tree.write(MODEL,encoding='utf-8',xml_declaration=True)
    results={'baseline_sha256':sha(BASELINE),'source_sha256':sha(SOURCE),'output_sha256':sha(MODEL),
             'center_xyz_m':center.tolist(),'outer_plane_clearance_m':float(clearance),
             'closure_plane_clearance_m':float(surface_clearance),'inner_ratio':INNER_RATIO,
             'center_core_diameter_m':diameter.tolist(),'openings':opening_records,
             'surface_solids':len(new),'closure_solids':len(closure),'center_solids':1,'records':rows}
    (D/'solid_build.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    print({k:v for k,v in results.items() if k not in ('openings','records')},flush=True)


if __name__=='__main__':
    main()
