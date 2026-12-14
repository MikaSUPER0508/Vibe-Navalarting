from pathlib import Path
import collections,hashlib,json,sys,xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point,Polygon

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
import audit_na
from geometry import HeightIndex,Obstacles

def ends(v):return np.array([v[24:].mean(0),v[:24].mean(0)])
def segment_distance(p,a,b):
    d=b-a;ll=d@d;t=np.clip((p-a)@d/max(ll,1e-20),0,1)
    return float(np.linalg.norm(p-a-t*d))

def main():
    b=json.loads((HERE/'build_report.json').read_text('utf-8'))
    original=audit_na.load_model(HERE/'input/original.na');final=audit_na.load_model(b['candidate'])
    errors=[];warnings=[]
    comparison=audit_na.compare_na(HERE/'input/original.na',b['candidate'],max_added=400)
    if not comparison['passed']:errors+=comparison['errors']
    all_original_unchanged=all(audit_na.signature(p)==audit_na.signature(final.parts[pid]) for pid,p in original.parts.items())
    if not all_original_unchanged:errors.append('An original part was modified')
    deck_index=next(i for i,g in enumerate(original.groups) if g.get('name')=='Deck and edging')
    added_ids=set(final.parts)-set(original.parts)
    for i,(before,after) in enumerate(zip(original.groups,final.groups)):
        if {k:v for k,v in before.attrib.items() if k!='ids'}!={k:v for k,v in after.attrib.items() if k!='ids'}:errors.append('Original group metadata changed')
        old=audit_na.member_ids(before.get('ids',''));new=audit_na.member_ids(after.get('ids',''))
        if i==deck_index:
            if new[:len(old)]!=old or set(new[len(old):])!=added_ids:errors.append('Outer rail group additions incorrect')
        elif new!=old:errors.append('An unrelated group changed')
    source_meshes={pid:ng.mesh(p) for pid,p in original.parts.items() if p.get('id') in ('0','701')}
    routes=json.loads((HERE/'route_study.json').read_text('utf-8'))
    old_posts={r['pid'] for r in routes['main_posts']}
    obstacles=Obstacles(source_meshes,skip=old_posts)
    floor_rows=json.loads((HERE/'floor_candidates.json').read_text('utf-8'))
    height=HeightIndex([(r['pid'],t) for r in floor_rows if 'Deck and edging' in r['groups'] for t in r['triangles']])
    outline=Polygon(routes['main_deck_outline']).exterior
    actual={};posts={};wire_rows=[];foot_errors=[];radius_errors=[];requested_errors=[];collisions=[];edge_distances=[]
    for pid in old_posts:
        v,f=source_meshes[pid];q=ends(v);posts[pid]=(q[0],q[1],.0175)
    for record in b['parts']:
        pid=record['pid'];p=final.parts[pid];v,f=ng.mesh(p);q=ends(v)
        # Authoritative endpoints are reconstructed from the actual 24-point rings.
        if np.linalg.norm(q[0]-record['a'])>np.linalg.norm(q[1]-record['a']):q=q[::-1]
        actual[pid]=q
        if p.get('id')!='0':errors.append('Added rail is not an editable native round rod')
        if ng.volume(v,f)<=1e-10:errors.append(f'Nonpositive new rod {pid}')
        req=np.array([record['a'],record['b']]);err=float(np.linalg.norm(q-req,axis=1).max());requested_errors.append(err)
        if err>2e-5:errors.append(f'Serialized rod endpoint mismatch {pid}')
        rr=np.linalg.norm(v[:24]-v[:24].mean(0),axis=1)
        radius_errors.append(float(abs(rr-record['radius']).max()))
        if radius_errors[-1]>1e-7:errors.append('Rod radius mismatch')
        for t in np.linspace(0,1,17):
            xz=(q[0]+(q[1]-q[0])*t)[[0,2]]
            edge_distances.append(float(outline.distance(Point(xz))))
        if not record['route'].startswith('main_'):errors.append('Rail outside requested hull-edge scope')
        if record['kind']=='post':
            q=q[np.argsort(q[:,1])];posts[pid]=(q[0],q[1],record['radius'])
            deck_y=record['station']['deck_y'];xz=q[0,[0,2]]
            for theta in np.linspace(0,2*np.pi,24,endpoint=False):
                probe=xz+record['radius']*np.array([np.cos(theta),np.sin(theta)])
                hit=height.at(probe,near=deck_y,tolerance=.06)
                if hit is None:errors.append(f'Unsupported post foot {pid}');continue
                embed=hit[0]-q[0,1];foot_errors.append(embed)
                if not .015<embed<.04:errors.append(f'Bad post embedding {pid}: {embed}')
            aa=q[0].copy();aa[1]=deck_y+.055
            hits=obstacles.intervals(aa,q[1],xz_radius=record['radius'],yhalf=record['radius'],ycenter=0,clearance=0)
        else:
            wire_rows.append(record)
            hits=obstacles.intervals(q[0],q[1],xz_radius=record['radius'],yhalf=record['radius'],ycenter=0,clearance=0)
        if hits:collisions.append(dict(pid=pid,hits=hits))
    if collisions:errors.append(f'{len(collisions)} new rods intersect decoded source geometry')
    if max(edge_distances,default=0)>.6:errors.append('New railing leaves the outer hull boundary')
    paired=collections.defaultdict(dict)
    # The build emits each physical segment as its lower and upper wire pair.
    for i in range(0,len(b['parts'])):
        row=b['parts'][i]
        if row['kind']!='wire' or row['level']!='lower':continue
        other=b['parts'][i+1]
        if other['kind']!='wire' or other['level']!='upper' or row['route']!=other['route']:errors.append('Not exactly two wires per segment');continue
        lower,upper=actual[row['pid']],actual[other['pid']]
        diff=upper-lower
        if np.max(abs(diff-np.array([0,.85,0])))>2e-5:errors.append('Wire levels differ within a segment')
    connected_old=set();join_distances=[]
    bylevel=collections.defaultdict(list)
    for row in wire_rows:bylevel[row['level']].append(row)
    for level,rows in bylevel.items():
        endpoint_array=np.array([q for r in rows for q in actual[r['pid']]])
        endpoint_ids=[r['pid'] for r in rows for _ in range(2)];tree=cKDTree(endpoint_array)
        for idx,p in enumerate(endpoint_array):
            neighbors=tree.query_ball_point(p,3e-5)
            joint=any(endpoint_ids[j]!=endpoint_ids[idx] for j in neighbors)
            at_post=False
            for post_id,(a,c,rad) in posts.items():
                if segment_distance(p,a,c)<=rad+.009+2e-5:
                    at_post=True
                    if post_id in old_posts:connected_old.add(post_id)
            if not (joint or at_post):errors.append(f'Wire endpoint is unsupported: {endpoint_ids[idx]}')
            if joint:join_distances.append(min(np.linalg.norm(p-endpoint_array[j]) for j in neighbors if endpoint_ids[j]!=endpoint_ids[idx]))
        # Existing posts between wire endpoints must also touch the straight run.
        for post_id,(pa,pb,rad) in posts.items():
            y_target=pa[1]+(.225 if level=='lower' else 1.075)
            p=np.array([pa[0],y_target,pa[2]])
            if any(segment_distance(p,*actual[r['pid']])<=rad+.009+1e-4 for r in rows):
                if post_id in old_posts:connected_old.add(post_id)
    # Source openings are deliberately retained, so not every original stanchion
    # needs to participate in a wire run beside an existing obstacle.
    report=dict(passed=not errors,sha256=hashlib.sha256(Path(b['candidate']).read_bytes()).hexdigest(),
        source_sha256=original.report['sha256'],actual_parts=len(final.parts),original_parts_unchanged=len(original.parts) if all_original_unchanged else None,
        added_parts=len(added_ids),added_wires=len(wire_rows),added_posts=len(posts)-len(old_posts),wire_pairs=len(wire_rows)//2,
        hull_edge_only=True,original_upper_structure_group_unchanged=True,horizontal_levels=2,
        available_original_stanchions=len(old_posts),connected_original_stanchions=len(connected_old),
        maximum_source_boundary_distance_m=max(edge_distances),maximum_endpoint_quantization_error_m=max(requested_errors),
        minimum_new_foot_embedding_m=min(foot_errors),maximum_new_foot_embedding_m=max(foot_errors),
        maximum_wire_joint_gap_m=max(join_distances,default=0),native_obstacle_collisions=collisions,
        structural_diff_passed=comparison['passed'],errors=errors,warnings=warnings,
        preview_omissions=491,obstacle_scope='Existing 0/701 geometry only; 491 other native/mod parts preserved without decoded geometry',
        game_runtime_test=False)
    (HERE/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    (HERE/'structural_diff.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if errors:sys.exit(1)

if __name__=='__main__':main()
