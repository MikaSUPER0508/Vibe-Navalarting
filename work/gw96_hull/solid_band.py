from collections import Counter, defaultdict
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET

from solid import (BASELINE, D, F, INNER_RATIO, MODEL, OUT, PAINT, SOURCE, attach_group,
                   candidate, center_for, closure_panels, exterior_data, f32_world, load_obj,
                   native, normals, np, open_loops, outward_faces, process_input, serialize,
                   sha, triangular_solid, unit)
from envelope import clip, trim_internal
from scipy.spatial import cKDTree
import networkx as nx

if not (D/'meshops.py').is_file():
    sys.path.insert(0,str(D.parent/'thunder_stage1'))
from meshops import compact, edge_faces, simplify

BAND_TOP = .75
BAND_NAME = 'Black waterline band'
COLORS = {**PAINT, BAND_NAME:'101112', 'Internal center':'65727B'}


def welded(triangles, labels):
    pts = triangles.reshape(-1,3).copy()
    pts[:,1][abs(pts[:,1])<1e-4] = 0
    pts = np.round(pts,6)
    p, ids = np.unique(pts,axis=0,return_inverse=True)
    root = np.arange(len(p))
    for a,b in cKDTree(p).query_pairs(1.5e-5,output_type='ndarray'):
        while a!=root[a]: a=root[a]
        while b!=root[b]: b=root[b]
        root[max(a,b)]=min(a,b)
    for i in range(len(root)):
        root[i]=root[root[i]]
    p,f,good = compact(p,root[ids].reshape(-1,3))
    return p,f,labels[good]


def reduce(triangles, labels, tolerance):
    p,f,lab = welded(triangles,labels)
    n = unit(normals(p[f]))
    x,y,z = p.T
    locked = (abs(y)<1e-7) | (abs(z)>98) | ((z>-80)&(z<-64)&(y>4.0))
    for (a,b),ids in edge_faces(f).items():
        if len(ids)==2 and n[ids[0]]@n[ids[1]]<.935:
            locked[[a,b]]=True
    f,lab = simplify(p,f,lab,locked,tolerance,min_faces=1540,passes=28)
    return p[f],lab


def color_blocks(t, lab):
    # The lower edge is coincident with the OBJ waterline.  Clip the whole
    # exterior rather than applying a skin, so the painted band is volumetric.
    low = t[:,1].min()
    high = t[:,1].max()
    if high<=0 or low>=BAND_TOP:
        return [(t,lab)]
    if low>=0 and high<=BAND_TOP:
        return [(t,BAND_NAME)]
    blocks=[]
    if low<0:
        blocks.append((clip(t,lambda p:-p[1]),lab))
    band = clip(t,lambda p:p[1])
    if len(band):
        band = clip(band,lambda p:BAND_TOP-p[1])
        blocks.append((band,BAND_NAME))
    if high>BAND_TOP:
        blocks.append((clip(t,lambda p:p[1]-BAND_TOP),lab))
    return [(q[[0,i,i+1]],g) for q,g in blocks for i in range(1,len(q)-1)
            if np.linalg.norm(normals(q[[0,i,i+1]]))>1e-9]


def grouped_patches(tris, groups, center):
    p,f,lab = welded(tris,np.array(groups))
    n = unit(normals(p[f]))
    graph = nx.Graph()
    native_tris={(0,1,2),(1,2,3)}
    for (a,b),owners in edge_faces(f).items():
        if len(owners)!=2:
            continue
        i,j = owners
        if lab[i]!=lab[j] or n[i]@n[j]<.88:
            continue
        t, u = f[i].tolist(),f[j].tolist()
        if t[(t.index(a)+1)%3]!=b:
            a,b=b,a
        if u[(u.index(b)+1)%3]!=a:
            continue
        k = next(c for c in t if c not in (a,b))
        l = next(c for c in u if c not in (a,b))
        if k==l:
            continue
        ring = p[[k,a,l,b]]
        edge = unit(np.roll(ring,-1,axis=0)-ring)
        quality = (np.cross(edge,np.roll(edge,-1,axis=0))@unit(n[i]+n[j])).min()
        if quality<.003:
            continue
        outer = ring[[0,1,3,2]]
        inner = center + (outer-center)*INNER_RATIO
        score = 1.3*(n[i]@n[j]) + .8*quality
        result = candidate(np.r_[outer,inner],(set(range(4)),native_tris))
        if result is not None:
            graph.add_edge(i,j,weight=int(score*10000),panel=result)
    used=set()
    solids=[]
    slivers=[]
    pairs = sorted(tuple(sorted(x)) for x in nx.max_weight_matching(graph,maxcardinality=True))
    for i,j in pairs:
        solids.append((graph[i][j]['panel'],lab[i]))
        used.update((i,j))
    for i,t in enumerate(p[f]):
        if i not in used:
            try:
                solids.append((triangular_solid(t,center),lab[i]))
            except ValueError:
                altitude = np.linalg.norm(normals(t))/np.linalg.norm(t-np.roll(t,1,axis=0),axis=1).max()
                if altitude>.0001:
                    raise
                slivers.append(float(altitude))
    return solids,len(f),slivers


def angular(tris, center):
    a,b,c = unit(tris-center).transpose(1,0,2)
    return 2*np.arctan2((a*np.cross(b,c)).sum(1),1+(a*b).sum(1)+(a*c).sum(1)+(b*c).sum(1))


def candidate_hull(tri, labels, center, closure, tolerance):
    reduced, lab = reduce(tri,labels,tolerance)
    reduced = np.concatenate([reduced,closure])
    lab = np.r_[lab,np.full(len(closure),'Deck and aft platforms')]
    change, report = trim_internal(reduced,center)
    outer = [(q,g) for i,(t,g) in enumerate(zip(reduced,lab)) for q in change.get(i,[t])]
    source_blocks = [(q,c) for t,g in outer for q,c in color_blocks(t,g)]
    t,c = zip(*source_blocks)
    solid,faces,slivers=grouped_patches(np.array(t),c,center)
    print('tolerance',tolerance,'post-QEM triangles',len(reduced),'envelope',report,'colored triangles',faces,
          'parts',len(solid)+1,'solid angle',float(angular(np.array(t),center).sum()),flush=True)
    return solid,{'simplification_tolerance':tolerance,'reduced_triangles':len(reduced),
                  'colored_triangles':faces,'trim':report,'discarded_numerical_slivers_m':slivers}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    tree,ship,parts,info = process_input()
    source = exterior_data(parts,info['records'])
    base_tri = np.concatenate([np.array(r['expected_world'])[f] for r,(_,v,f,_) in zip(info['records'],source)])
    assert np.max(np.abs(base_tri-np.concatenate([v[f] for _,v,f,_ in source])))<1e-5
    labels = np.array([r['group'] for r in info['records'] for i in r['outer_triangles']])
    center,margin = center_for(base_tri)
    obj_v,obj_f=load_obj(SOURCE)
    obj_v=np.array(obj_v)
    polys,incid = outward_faces(obj_v,obj_f)
    # Two loops mark interpenetrating aft structures. Trim by the exterior
    # depth envelope; only the narrow third loop is an actual exterior opening.
    all_closures,loop_info = closure_panels(obj_v,polys,incid,center)
    closure = np.array([t for t in all_closures if t[:,1].min()>9.7])
    for tolerance in (.018,.026,.036,.050,.07):
        solids, report = candidate_hull(base_tri,labels,center,closure,tolerance)
        if len(solids)+1<=1200:
            break
    else:
        raise ValueError(f'Piece cap: {len(solids)+1}')
    diameter = np.array([.048,.051,.51])
    core = np.array([[x,y,z] for z in [1,-1] for y in [1,-1] for x in [1,-1]])*(diameter*.5)+center
    assert native.volume(core,F)>0
    assert np.linalg.norm(core-center,axis=1).max()<margin
    solids.append(((core,[]),'Internal center'))

    ship.remove(ship.find('partGroups'))
    for p in parts.values():
        ship.remove(p)
    groups=ET.SubElement(ship,'partGroups')
    collected=defaultdict(list)
    records=[]
    for i,((v,faces),label) in enumerate(solids,1):
        part = serialize(i,v,COLORS[label])
        ship.insert(list(ship).index(groups),part)
        collected[label].append(i)
        records.append({'id':i,'group':label,'outer_triangles':faces,'expected_world':v.tolist()})
    for name in COLORS:
        if name in collected:
            attach_group(ship,name,collected[name])
    ship.set('description','GW96 | Solid hull | Y=0..0.75 black waterline | +Z bow')
    ET.indent(tree)
    tree.write(MODEL,encoding='utf-8',xml_declaration=True)
    report.update({'model_sha256':sha(MODEL),'baseline_sha256':sha(BASELINE),'source_sha256':sha(SOURCE),
                   'parts':len(records),'groups':{k:len(v) for k,v in collected.items()},
                   'waterline_y_m':[0.,BAND_TOP],'core_center_xyz_m':center.tolist(),
                   'kernel_margin_before_m':float(margin),'core_diameter_m':diameter.tolist(),
                   'source_boundary_loops':loop_info,'aft_slit_triangles':len(closure),'records':records})
    (D/'solid_band_build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print({k:v for k,v in report.items() if k not in ('records','source_boundary_loops')},flush=True)


if __name__=='__main__':
    main()
