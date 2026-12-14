from collections import Counter, defaultdict
import copy
from itertools import combinations
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from snapshot import D,TOLERANCE,canon,digest,parse,save

sys.path[:0]=[str(D.parent/'petro_funnels_20261116'/'_deps'),
              str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts')]
import numpy as np
from scipy.spatial import cKDTree
import native_geometry as ng


SOURCE=D/'input.na'
TARGET=D/'candidate.na'
EDGES=np.array([(0,1),(0,2),(0,4),(1,3),(1,5),(2,3),(2,6),(3,7),(4,5),(4,6),(5,7),(6,7)])
NAMES={'0':'水上船壳','1':'主甲板','2':'五层水线','3':'水下船壳','4':'上层建筑',
       '5':'烟囱','6':'炮座','7':'甲板边缘','8':'推进轴与支架','9':'上层建筑细部'}
FORMATS={'701','0','1669'}
SOURCE_TAGS=D.parent/'petro_superstructure_v11_20261116'/'build_manifest.json'


def group_map(root):
    out=defaultdict(set)
    for g in root.findall('./ship/partGroups/group'):
        for i in g.get('ids','').split(','):
            if i:
                out[int(i)].add(g.get('hotkey'))
    return out


def vec(e,tag):
    node=e.find(tag)
    d=1. if tag=='scale' else 0.
    return np.array([float(node.get(k,d)) if node is not None else d for k in 'xyz'])


def summary_regions(ids,groups):
    hit=Counter()
    for p in ids:
        for g in groups[p] or ['其他']:
            hit[NAMES.get(g,g)]+=1
    return dict(hit)


def local_meshes(by):
    archive=D/'local_prefabs.npz'
    prefabs={}
    if archive.exists():
        with np.load(archive) as data:
            prefabs={k[1:]:(np.array(data[k]),np.array(data['f'+k[1:]])) for k in data.files if k.startswith('v')}
    for part_id,e in by.items():
        typ=e.get('id')
        if typ in ('701','0'):
            v,f=ng.mesh(e)
        elif typ=='1669':
            filename=D/'freeform.txt'
            lines=filename.read_text('utf-8-sig').splitlines()
            mark,iden,nv,nf=lines[0].split();nv,nf=int(nv),int(nf)
            assert mark=='part' and iden==str(part_id) and len(lines)==nv+nf+1
            v=np.array([list(map(float,l.split()[1:])) for l in lines[1:nv+1]])
            v=vec(e,'position')+(v*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
            f=np.array([list(map(int,l.split()[1:4])) for l in lines[nv+1:]])
        elif typ in prefabs:
            v,f=prefabs[typ]
            v=vec(e,'position')+(v*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
        else:
            continue
        yield part_id,v,f


def vertices_701(by):
    ids=[i for i,p in by.items() if p.get('id')=='701']
    mats=np.stack([ng.mesh(by[i])[0] for i in ids])
    return ids,mats


def cluster_points(points,tol):
    pairs=cKDTree(points).query_pairs(tol,output_type='ndarray')
    parent=np.arange(len(points))

    def root(k):
        while parent[k]!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k

    for a,b in pairs:
        a,b=root(a),root(b)
        if a!=b:
            parent[max(a,b)]=min(a,b)
    roots=np.fromiter((root(k) for k in range(len(points))),dtype=int)
    members=defaultdict(list)
    for i,k in enumerate(roots):
        members[k].append(i)
    return roots,members


def shared_edges(points,owners,roots):
    result=defaultdict(list)
    for segment in (np.arange(len(owners))[:,None,None]*8+EDGES[None,:,:]).reshape(-1,2):
        a,b=segment
        if roots[a]==roots[b] or np.linalg.norm(points[a]-points[b])<.018:
            continue
        key=tuple(sorted([roots[a],roots[b]]))
        result[key].append((a,b,owners[a//8]))
    return {k:v for k,v in result.items() if len({part for a,b,part in v})>1}


def evaluate_cluster(indices,points):
    v=points[indices]
    dist=np.linalg.norm(v[:,None,:]-v[None,:,:],axis=2)
    width=float(dist.max())
    if width>TOLERANCE+1e-9:
        return None,'chain_exceeds_tolerance'
    # Two pre-existing coincident nodes within one 701 may represent a true
    # triangular face. Leave the entire junction fixed if welding would
    # merge two geometrically distinct corners of that part.
    per_part=defaultdict(list)
    for a,pos in zip(indices,v):
        per_part[a//8].append(pos)
    if any(np.max(np.linalg.norm(np.asarray(x)-x[0],axis=1))>1e-7 for x in per_part.values()):
        return None,'same_part_corners'
    center=np.median(v,axis=0)
    return (center,width),None


def normal_vectors(v):
    t=v[ng.F]
    return np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])


def valid_adjustment(a,b):
    vol0=ng.volume(a,ng.F);vol1=ng.volume(b,ng.F)
    if abs(vol0)<1e-10 or vol0*vol1<=0 or abs(vol1/vol0-1.)>.035:
        return False
    n0=normal_vectors(a);n1=normal_vectors(b)
    q0=np.linalg.norm(n0,axis=1);q1=np.linalg.norm(n1,axis=1)
    solid=q0>1e-9
    if np.any(q1[solid]<.75*q0[solid]) or np.any(q1[~solid]>np.maximum(4e-7,2*q0[~solid])):
        return False
    cosine=np.sum(n0[solid]*n1[solid],axis=1)/(q0[solid]*q1[solid])
    return bool(np.all(cosine>np.cos(np.deg2rad(4.))))


def snap_plan(ids,before,by):
    points=before.reshape(-1,3)
    roots,members=cluster_points(points,TOLERANCE)
    edges=shared_edges(points,ids,roots)
    edge_nodes={node for pair in edges for node in pair}
    related={root for root,v in members.items() if len({i//8 for i in v})>1}
    by_node={};rejected={}
    approximate_duplicate_ids=set()
    for root in sorted(edge_nodes):
        ix=members[root]
        result,why=evaluate_cluster(ix,points)
        if not result:
            rejected[root]=why
            continue
        center,width=result
        if width<=.000006:
            continue
        if any(set(by[ids[k//8]].attrib) & {'customPartId','isCustomPart','mirroredPartId','modId'} for k in ix):
            rejected[root]='linked part'
            continue
        by_node[root]=(ix,center,width)

    # Reject a risky junction atomically, including the same corner on all
    # neighboring panels. Re-check after removing it from the plan.
    untouched=before.reshape(-1,3)
    while True:
        planned=untouched.copy()
        for indices,center,width in by_node.values():
            planned[indices]=center
        after=planned.reshape(-1,8,3)
        edits=np.flatnonzero(np.max(np.linalg.norm(after-before,axis=2),axis=1)>1e-10)
        bad=[i for i in edits if not valid_adjustment(before[i],after[i])]
        if not bad:
            break
        for k in bad:
            for cluster in set(roots[k*8:(k+1)*8]) & by_node.keys():
                rejected[cluster]='thin or folded face check'
                del by_node[cluster]

    centers=[]
    for node,(ix,center,width) in sorted(by_node.items()):
        centers.append(dict(node=int(node),part_nodes=[[ids[i//8],int(i%8)] for i in ix],
                            position=center.tolist(),before_mm=width*1000))
    meta=dict(eligible_shared_edges=len(edges),shared_vertex_clusters=len(related),
              common_edge_vertex_clusters=len(edge_nodes),non_edge_close_clusters=len(related-edge_nodes),
              snapped_clusters=len(centers),rejected=Counter(rejected.values()),
              snap_vertices=centers,edited_ids=[ids[k] for k in edits])
    return after,meta


def write_world(part,target,original):
    r=ng.rotation(part.find('rotation'))
    local=((target-vec(part,'position'))@r)/vec(part,'scale')
    xy=part.find('vertexData')
    for j,label in enumerate(ng.PRE):
        if np.linalg.norm(target[j]-original[j])>1e-10:
            for k,value in zip('xyz',local[j]):
                xy.set(label+k,ng.fmt(value,9))


def nearby_edges(ids,v,radius=.028):
    seg=v[:,EDGES].reshape(-1,2,3)
    length=np.linalg.norm(seg[:,0]-seg[:,1],axis=1)
    p=cKDTree(seg.mean(1)).query_pairs(radius,output_type='ndarray')
    candidates=p[(p[:,0]//12!=p[:,1]//12)&(length[p].min(1)>.035)]
    l,r=seg[candidates[:,0]],seg[candidates[:,1]]
    direct=np.linalg.norm(l-r,axis=2);flip=np.linalg.norm(l-r[:,::-1],axis=2)
    dist=np.minimum(direct.max(1),flip.max(1))
    hits=defaultdict(list)
    for i in np.flatnonzero((dist>TOLERANCE+1e-7)&(dist<=radius)):
        a,b=candidates[i]
        ends=(direct if direct[i].max()<=flip[i].max() else flip)[i]
        key=tuple(sorted([ids[a//12],ids[b//12]]))
        hits[key].append(dict(edge1=int(a%12),edge2=int(b%12),max_mm=float(dist[i]*1000),
                              min_mm=float(ends.min()*1000),center=(l[i].mean(0)+r[i].mean(0)).tolist()))
    out=[]
    for key,value in hits.items():
        peak=max(value,key=lambda row:row['max_mm'])
        out.append(dict(parts=list(key),matched_edges=len(value),maximum_mm=peak['max_mm'],
                        endpoint_minimum_mm=min(q['min_mm'] for q in value),location=(np.array(peak['center'])/2).tolist()))
    return sorted(out,key=lambda row:(-row['matched_edges'],-row['maximum_mm']))


def audit_mesh_quality(by,geometry):
    volumes={};weak={}
    for i,(v,f) in geometry.items():
        if not np.isfinite(v).all() or f.min()<0 or f.max()>=len(v):
            weak[i]='invalid mesh coordinate or triangle'
            continue
        if by[i].get('id') in FORMATS:
            signed_volume=ng.volume(v,f)
            volumes[i]=signed_volume
            if abs(signed_volume)<1e-9:
                weak[i]='zero enclosed volume'
    return weak,volumes


def main():
    snap=json.loads((D/'snapshot.json').read_text('utf8'))
    assert digest(SOURCE)==snap['source_sha256']
    root,by=parse(SOURCE);groups=group_map(root)
    ids,before=vertices_701(by)
    after,plan=snap_plan(ids,before,by)
    for k,i in enumerate(ids):
        if i in plan['edited_ids']:
            write_world(by[i],after[k],before[k])
    ET.ElementTree(root).write(TARGET,encoding='utf-8',xml_declaration=True)

    root_old,base=parse(SOURCE);root_new,new=parse(TARGET)
    changed={i for i in base if canon(base[i])!=canon(new[i])}
    assert changed==set(plan['edited_ids']) and base.keys()==new.keys()
    for i in changed:
        a=copy.deepcopy(base[i]);b=copy.deepcopy(new[i])
        a.find('vertexData').attrib={};b.find('vertexData').attrib={}
        assert canon(a)==canon(b)
    for r in (root_old,root_new):
        ship=r.find('ship');ship[:]=[e for e in ship if e.tag!='part']
    assert canon(root_old)==canon(root_new)
    _,actual=vertices_701(new)
    moved=np.linalg.norm(actual-before,axis=2)
    assert moved.max()<=TOLERANCE+1.5e-8
    index={i:j for j,i in enumerate(ids)}
    for row in plan['snap_vertices']:
        p=np.array([actual[index[i],corner] for i,corner in row['part_nodes']])
        row['after_mm']=float(np.linalg.norm(p[:,None,:]-p[None,:,:],axis=2).max()*1000)
        assert row['after_mm']<.00002
    for i in changed:
        k=index[i];assert valid_adjustment(before[k],actual[k])
    old_mesh={i:(v,f) for i,v,f in local_meshes(base)}
    geometry=dict(old_mesh)
    for i in changed:
        geometry[i]=ng.mesh(new[i])
    weak0,vol0=audit_mesh_quality(base,old_mesh)
    weak1,vol1=audit_mesh_quality(new,geometry)
    assert weak0==weak1
    flagged=nearby_edges(ids,actual)
    report=dict(file=str(TARGET),source_sha256=snap['source_sha256'],candidate_sha256=digest(TARGET),tolerance_m=TOLERANCE,
                part_count=len(new),vertex_edit_hulls_scanned=len(ids),native_geometry_checked=len(geometry),
                remaining_parts_by_type=Counter(e.get('id') for i,e in new.items() if i not in geometry),
                native_geometry_by_zone=summary_regions(geometry,groups),
                repaired_part_groups=summary_regions(changed,groups),
                maximum_movement_mm=float(moved.max()*1000),changed_vertices=int((moved>1e-8).sum()),
                baseline_mesh_warnings=weak0,nearby_edges_more_than_tolerance=flagged,
                **plan)
    save('snap_report.json',report)
    print(json.dumps({k:report[k] for k in ('candidate_sha256','part_count','vertex_edit_hulls_scanned',
          'native_geometry_checked','remaining_parts_by_type','maximum_movement_mm','changed_vertices',
          'snapped_clusters','eligible_shared_edges','repaired_part_groups','rejected','baseline_mesh_warnings')},ensure_ascii=False))
    print('edited',len(changed),'nearby edge pairs above threshold',len(flagged),
          '; with >=2 corresponding edges',sum(q['matched_edges']>=2 for q in flagged))


if __name__=='__main__':
    main()
