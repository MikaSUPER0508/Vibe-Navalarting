from pathlib import Path
import copy, hashlib, itertools, json, sys, xml.etree.ElementTree as ET
import numpy as np

HERE=Path(__file__).resolve().parent
SKILL=Path(r'C:\Users\11596\.codex\skills\navalart-native-shipwright\scripts')
if (HERE/'tools').is_dir():SKILL=HERE/'tools'
sys.path.insert(0,str(SKILL))
import native_geometry as ng

RISE=0.1935
OFFSET=0.2
DECK_THICKNESS=0.156
CANDIDATE_NAME='HMS St Vincent V13.2 - Flared Bulwarks and Decks.na'

def vertex_part(pid,bottom,top,source,color_source=None):
    # Both input faces run counterclockwise in native X,Z. Keep native F's diagonal.
    world=np.array([bottom[0],bottom[1],bottom[3],bottom[2],top[0],top[1],top[3],top[2]],float)
    return world_part(pid,world,source,color_source)

def world_part(pid,world,source,color_source=None):
    assert ng.volume(world,ng.F)>1e-10
    # Quarter-meter pivots give shared quantized world boundaries stable decimal reconstruction.
    pivot=np.round(world.mean(0)*4)/4
    local=np.round(world-pivot,5)
    p=ET.Element('part',id='701',instanceId=str(pid))
    if 'ignorePhysics' in source.attrib:p.set('ignorePhysics',source.get('ignorePhysics'))
    ET.SubElement(p,'vertexData',**{pre+axis:ng.fmt(local[i,k]) for i,pre in enumerate(ng.PRE) for k,axis in enumerate('xyz')},sym='None')
    ET.SubElement(p,'position',**{axis:ng.fmt(pivot[k]) for k,axis in enumerate('xyz')})
    ET.SubElement(p,'rotation',x='0',y='0',z='0')
    ET.SubElement(p,'scale',x='1',y='1',z='1')
    c=(color_source if color_source is not None else source).find('color')
    p.append(copy.deepcopy(c))
    p.append(copy.deepcopy(source.find('armor')))
    assert ng.volume(*ng.mesh(p))>1e-10
    return p

def native_orders(world):
    bits=[(u,w,h) for h in (0,1) for w in (0,1) for u in (0,1)]
    bit_index={q:i for i,q in enumerate(bits)}
    seen=set()
    # Try the original native diagonal first.
    yield world
    seen.add(tuple(world.ravel()))
    for perm in itertools.permutations(range(3)):
        for flip in itertools.product((0,1),repeat=3):
            indices=[bit_index[tuple((q[perm[k]]+flip[k])%2 for k in range(3))] for q in bits]
            alternative=world[indices]
            key=tuple(alternative.ravel())
            if key in seen or ng.volume(alternative,ng.F)<=1e-10:continue
            seen.add(key)
            yield alternative

def build():
    data=(HERE/'input/original.na').read_bytes()
    root=ET.fromstring(data);ship=root.find('ship')
    parts={int(p.get('instanceId')):p for p in ship.findall('part')}
    topology=json.loads((HERE/'topology_FF0000.json').read_text('utf-8'))
    orientation=json.loads((HERE/'orientation.json').read_text('utf-8'))
    normals={};chain_for={}
    for ch in topology['chains']:
        flip=-1 if orientation[ch['index']]['score']<0 else 1
        for row in orientation[ch['index']]['evidence']:
            normals[row['pid']]=np.array(row['normal'])*flip
            chain_for[row['pid']]=ch['index']
    items=topology['items']
    shifts={};canonical={}
    for idx,item in enumerate(items):
        n=normals[item['pid']]
        for end in (0,1):
            key=2*idx+end
            shifts[key]=n*OFFSET
            ids=item['end_ids'][end]
            boundary=np.array(item['top'])[ids]
            # Index 0=inner, 1=outer, independently of per-part vertex order.
            order=np.argsort(boundary[:,[0,2]]@n)
            canonical[key]=boundary[order].copy()
    for a,b,d in topology['connections']:
        na=normals[items[a//2]['pid']];nb=normals[items[b//2]['pid']]
        if np.linalg.norm(na-nb)<1e-5: shift=(na+nb)/2*OFFSET
        else:shift=np.linalg.solve(np.array([na,nb]),np.array([OFFSET,OFFSET]))
        assert np.linalg.norm(shift)<OFFSET*4,(a,b,shift)
        shared=(canonical[a]+canonical[b])/2
        # Intersect actual long-edge lines, so correcting an old mismatched end
        # does not move the new base sideways off the supporting wall surface.
        for side in (0,1):
            pa=canonical[a][side,[0,2]];pb=canonical[b][side,[0,2]]
            ta=canonical[a^1][side,[0,2]]-pa
            tb=canonical[b^1][side,[0,2]]-pb
            mat=np.column_stack((ta,-tb))
            if abs(np.linalg.det(mat))>1e-8:
                alpha,beta=np.linalg.solve(mat,pb-pa)
                cross=pa+alpha*ta
                assert np.linalg.norm(cross-shared[side,[0,2]])<.01
                shared[side,[0,2]]=cross
        shifts[a]=shifts[b]=shift
        canonical[a]=canonical[b]=shared
    # These two tiny, unmarked corner plates lie between red segments. Their
    # standard offsets would collapse the corner. Meet the two red caps at
    # a shared upper miter, leaving all three original lower plates untouched.
    corner_miters=[(3404,3406,3405),(3411,3413,3412)]
    special_tops={}
    for pid_a,pid_b,corner_pid in corner_miters:
        ia=next(i for i,it in enumerate(items) if it['pid']==pid_a)
        ib=next(i for i,it in enumerate(items) if it['pid']==pid_b)
        ea,eb=min(((a,b) for a in (0,1) for b in (0,1)),
            key=lambda ab:np.linalg.norm(np.array(items[ia]['ends'][ab[0]])-np.array(items[ib]['ends'][ab[1]])))
        shared=[]
        for side in (0,1):
            pa=canonical[2*ia+ea][side,[0,2]]+normals[pid_a]*OFFSET
            pb=canonical[2*ib+eb][side,[0,2]]+normals[pid_b]*OFFSET
            ta=canonical[2*ia+(ea^1)][side,[0,2]]-canonical[2*ia+ea][side,[0,2]]
            tb=canonical[2*ib+(eb^1)][side,[0,2]]-canonical[2*ib+eb][side,[0,2]]
            alpha,beta=np.linalg.solve(np.column_stack((ta,-tb)),pb-pa)
            cross=pa+alpha*ta
            shared.append([cross[0],(items[ia]['height']+items[ib]['height'])/2+RISE,cross[1]])
        special_tops[2*ia+ea]=special_tops[2*ib+eb]=np.array(shared)
    added=[];mappings=[];next_id=max(parts)+1
    for idx,item in enumerate(items):
        bottom=np.array(item['top']);top=bottom.copy();n=normals[item['pid']]
        for end in (0,1):
            key=2*idx+end;ids=item['end_ids'][end]
            order=np.argsort(bottom[ids][:,[0,2]]@n)
            for k,source_index in enumerate(np.array(ids)[order]):
                bottom[source_index]=canonical[key][k]
                top[source_index]=canonical[key][k]
                top[source_index,[0,2]]+=shifts[key]
                top[source_index,1]+=RISE
                if key in special_tops:top[source_index]=special_tops[key][k]
        p=vertex_part(next_id,bottom,top,parts[item['pid']])
        added.append(p)
        mappings.append(dict(new_id=next_id,parent_id=item['pid'],kind='flared_bulwark',chain=chain_for[item['pid']],
            normal=n.tolist(),bottom_requested=bottom.tolist(),top_requested=top.tolist()))
        next_id+=1
    # Close the narrow original gray corner beneath each upper miter with one
    # real wedge. Its outer/inner faces are triangles; the native end faces must
    # use exactly the same diagonals as the neighboring red caps.
    def triangle_key(tri):
        return tuple(sorted(tuple(np.round(p,5)) for p in tri))
    cap_by_parent={m['parent_id']:p for m,p in zip(mappings,added)}
    for pid_a,pid_b,corner_pid in corner_miters:
        source=parts[corner_pid];cv,_=ng.mesh(source)
        bottom=cv[cv[:,1]>cv[:,1].max()-.0001]
        center=bottom[:,[0,2]].mean(0)
        bottom=bottom[np.argsort(np.arctan2(bottom[:,2]-center[1],bottom[:,0]-center[0]))]
        cap_meshes=[ng.mesh(cap_by_parent[pid])[0] for pid in (pid_a,pid_b)]
        top=[];snapped=[]
        for q in bottom:
            ci,vi=min(((ci,vi) for ci in (0,1) for vi in range(4)),key=lambda ij:np.linalg.norm(cap_meshes[ij[0]][ij[1]]-q))
            assert np.linalg.norm(cap_meshes[ci][vi]-q)<.001
            snapped.append(cap_meshes[ci][vi]);top.append(cap_meshes[ci][vi+4])
        bottom=np.array(snapped);top=np.array(top)
        connector_points={tuple(np.round(q,5)) for q in [*bottom,*top]}
        cap_options=[]
        for cap_v in cap_meshes:
            opts=[]
            original_keys={triangle_key(tri) for tri in cap_v[ng.F]}
            for alternative in native_orders(cap_v):
                keys={triangle_key(tri) for tri in alternative[ng.F]}
                ends={key for key in keys if all(q in connector_points for q in key)}
                assert len(ends)==2
                opts.append((len(keys-original_keys),alternative,ends))
            cap_options.append(opts)
        options=[]
        world=np.array([bottom[0],bottom[1],bottom[3],bottom[2],top[0],top[1],top[3],top[2]])
        for alternative in native_orders(world):
            p=world_part(next_id,alternative,source,parts[pid_a]);v,f=ng.mesh(p)
            keys={triangle_key(tri) for tri in v[f]}
            compatible=[]
            for opts in cap_options:
                matches=[opt for opt in opts if opt[2]<=keys]
                if not matches:break
                compatible.append(min(matches,key=lambda opt:opt[0]))
            if len(compatible)==2:options.append((sum(opt[0] for opt in compatible),p,compatible))
        assert options,corner_pid
        changes,p,compatible=min(options,key=lambda opt:opt[0])
        for parent_id,opt in zip((pid_a,pid_b),compatible):
            replacement=world_part(int(cap_by_parent[parent_id].get('instanceId')),opt[1],parts[parent_id])
            old=cap_by_parent[parent_id];old.clear();old.attrib.update(replacement.attrib);old.extend(list(replacement))
        added.append(p)
        mappings.append(dict(new_id=next_id,parent_id=corner_pid,kind='corner_transition',
            neighbors=[pid_a,pid_b],bottom_requested=bottom.tolist(),top_requested=top.tolist(),shared_end_triangles=4))
        next_id+=1
    greens=[p for p in parts.values() if p.find('color') is not None and p.find('color').get('hex')=='00FF00']
    for p in greens:
        v,f=ng.mesh(p);bottom=v[v[:,1]>v[:,1].max()-.0001]
        assert len(bottom)==4
        center=bottom[:,[0,2]].mean(0)
        order=np.argsort(np.arctan2(bottom[:,2]-center[1],bottom[:,0]-center[0]));bottom=bottom[order]
        top=bottom+np.array([0,DECK_THICKNESS,0])
        new=vertex_part(next_id,bottom,top,p,parts[2932])
        added.append(new)
        mappings.append(dict(new_id=next_id,parent_id=int(p.get('instanceId')),kind='deck',
            bottom_requested=bottom.tolist(),top_requested=top.tolist()))
        next_id+=1
    for p in added:ship.append(p)
    for g in ship.findall('./partGroups/group'):
        old=set(map(int,filter(None,g.get('ids','').split(','))))
        inherited=[str(m['new_id']) for m in mappings if m['parent_id'] in old]
        if inherited:g.set('ids',g.get('ids').rstrip(',')+','+','.join(inherited))
    ET.indent(root,space='  ')
    out=HERE/CANDIDATE_NAME
    ET.ElementTree(root).write(out,encoding='utf-8',xml_declaration=True)
    report=dict(source=str((HERE/'input/original.na').resolve()),source_sha256=hashlib.sha256(data).hexdigest(),
        candidate=str(out.resolve()),candidate_sha256=hashlib.sha256(out.read_bytes()).hexdigest(),
        source_parts=len(parts),final_parts=len(parts)+len(added),added_parts=len(added),
        added_bulwarks=sum(m['kind']=='flared_bulwark' for m in mappings),
        added_corner_transitions=sum(m['kind']=='corner_transition' for m in mappings),added_decks=sum(m['kind']=='deck' for m in mappings),
        removed_original_parts=[],modified_original_parts=[],retained_original_marker_colors=True,
        reference_parameters=dict(rise=RISE,outward_offset=OFFSET,deck_thickness=DECK_THICKNESS,deck_color='68747D'),
        mappings=mappings,topology_source='topology_FF0000.json',game_runtime_test=False,
        upper_corner_miters=[dict(parents=[a,b],retained_unmarked_corner=c) for a,b,c in corner_miters],
        inherited_parent_bottom_join_max_m=topology['maximum_join_distance'])
    (HERE/'build_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('mappings',)},ensure_ascii=False,indent=2))

if __name__=='__main__':build()
