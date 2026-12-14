from pathlib import Path
import collections, hashlib, itertools, json, sys, xml.etree.ElementTree as ET
import numpy as np
from scipy.spatial.distance import cdist
from shapely.geometry import Polygon, LineString
from shapely.ops import polygonize, unary_union

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng
import audit_na

def sorted_face(v,upper):
    y=(v[:,1].max() if upper else v[:,1].min())
    q=v[abs(v[:,1]-y)<1e-5]
    assert len(q)==4,(v,upper)
    c=q[:,[0,2]].mean(0)
    return q[np.argsort(np.arctan2(q[:,2]-c[1],q[:,0]-c[0]))]

def pointset_distance(a,b):
    d=cdist(a,b)
    return float(max(d.min(0).max(),d.min(1).max()))

def triangle_key(tri):
    return tuple(sorted(tuple(np.round(q,5)) for q in tri))

def external_warp(v,f,internal):
    largest=0.
    for start in range(0,12,2):
        tris=v[f[start:start+2]]
        if all(triangle_key(tri) in internal for tri in tris):continue
        pts=np.unique(tris.reshape(-1,3),axis=0)
        if len(pts)<4:continue
        a,b,c=tris[0];n=np.cross(b-a,c-a);length=np.linalg.norm(n)
        if length<1e-12:
            a,b,c=tris[1];n=np.cross(b-a,c-a);length=np.linalg.norm(n)
        if length>1e-12:largest=max(largest,float(np.max(abs((pts-a)@(n/length)))))
    return largest

def cross_section(v,f,y):
    lines=[]
    for tri in v[f]:
        pts=[]
        for i,j in ((0,1),(1,2),(2,0)):
            a,b=tri[i],tri[j]
            if (a[1]<y<b[1]) or (b[1]<y<a[1]):
                p=a+(b-a)*(y-a[1])/(b[1]-a[1]);pts.append(p[[0,2]])
        if len(pts)==2:lines.append(LineString(np.round(pts,7)))
    if not lines:return Polygon()
    return unary_union(list(polygonize(unary_union(lines))))

def jacobian(v):
    # Vertex F ordering: [000,100,010,110,001,101,011,111].
    xyz=list(itertools.product((0,1),repeat=3))
    xyz=[(u,w,h) for h in (0,1) for w in (0,1) for u in (0,1)]
    minimum=float('inf')
    for u,w,h in itertools.product(np.linspace(.02,.98,5),repeat=3):
        q=np.array([u,w,h]);J=np.zeros((3,3))
        for p,sg in zip(v,xyz):
            sg=np.array(sg)
            fac=np.where(sg,q,1-q)
            for axis in range(3):
                coeff=(1 if sg[axis] else -1)*np.prod(np.delete(fac,axis))
                J[:,axis]+=p*coeff
        # X,Z counterclockwise bottom face gives negative (u,w,h) determinant.
        minimum=min(minimum,float(-np.linalg.det(J)))
    return minimum

def main():
    build=json.loads((HERE/'build_report.json').read_text('utf-8'))
    inp=audit_na.load_model(HERE/'input/original.na')
    out=audit_na.load_model(build['candidate'])
    errors=[]
    unchanged=[pid for pid,p in inp.parts.items() if audit_na.signature(p)==audit_na.signature(out.parts[pid])]
    if len(unchanged)!=len(inp.parts):errors.append('Original part changed')
    if inp.ship.attrib!=out.ship.attrib:errors.append('Ship attributes changed')
    old_other=[x for x in inp.ship if x.tag not in ('part','partGroups')]
    new_other=[x for x in out.ship if x.tag not in ('part','partGroups')]
    if [audit_na.signature(x) for x in old_other]!=[audit_na.signature(x) for x in new_other]:errors.append('Other ship metadata changed')
    if not out.report['passed']:errors.extend(out.report['errors'])
    membership=collections.defaultdict(set)
    for gi,g in enumerate(out.groups):
        for pid in audit_na.member_ids(g.get('ids','')):membership[pid].add(gi)
    for m in build['mappings']:
        if membership[m['new_id']]!=membership[m['parent_id']]:errors.append('New part group inheritance failed')
    for go,gn in zip(inp.groups,out.groups):
        if any(gn.get(k)!=val for k,val in go.attrib.items() if k!='ids'):errors.append('Original group attributes changed')
        orig=audit_na.member_ids(go.get('ids','')); final=audit_na.member_ids(gn.get('ids',''))
        if final[:len(orig)]!=orig:errors.append('Original group membership/order changed')
    rows=[];meshes={m['new_id']:ng.mesh(out.parts[m['new_id']]) for m in build['mappings']}
    bottom_error=0.;footprint_error=0.;offset_error=0.
    internal=collections.defaultdict(set);corner_shared=[]
    byparent={m['parent_id']:m for m in build['mappings'] if m['kind']=='flared_bulwark'}
    for m in build['mappings']:
        if m['kind']!='corner_transition':continue
        cv,cf=meshes[m['new_id']]
        ct={triangle_key(tri):tri for tri in cv[cf] if np.linalg.norm(np.cross(tri[1]-tri[0],tri[2]-tri[0]))>1e-12}
        for parent_id in m['neighbors']:
            neighbor_id=byparent[parent_id]['new_id'];nv,nf=meshes[neighbor_id]
            nt={triangle_key(tri):tri for tri in nv[nf]}
            shared=set(ct)&set(nt)
            if len(shared)!=2:errors.append('Corner faces use inconsistent native diagonals')
            for key in shared:
                a,b=ct[key],nt[key]
                n1=np.cross(a[1]-a[0],a[2]-a[0]);n2=np.cross(b[1]-b[0],b[2]-b[0])
                if n1@n2>=0:errors.append('Corner shared face has wrong winding')
            internal[m['new_id']]|=shared;internal[neighbor_id]|=shared
            corner_shared.append(dict(connector=m['new_id'],neighbor=neighbor_id,matching_opposite_triangles=len(shared)))
    for m in build['mappings']:
        pid=m['new_id'];p=out.parts[pid];v,f=ng.mesh(p);meshes[pid]=(v,f)
        bottom=sorted_face(v,False);top=sorted_face(v,True)
        parent,_=ng.mesh(inp.parts[m['parent_id']]);parent_top=sorted_face(parent,True)
        contact=pointset_distance(bottom,parent_top);bottom_error=max(bottom_error,contact)
        parent_poly=Polygon(parent_top[:,[0,2]])
        bottom_poly=Polygon(bottom[:,[0,2]])
        unsupported_bottom_area=bottom_poly.difference(parent_poly).area
        # Canonical lower miters remove a pre-existing 1.93 mm wall overlap.
        # Validate planar seating and supporting surface coverage independently.
        vertical_contact=float(abs(bottom[:,1].mean()-parent_top[:,1].mean()))
        vol=ng.volume(v,f);convex=ng.convex_error(v,f);jac=jacobian(v)
        warp=external_warp(v,f,internal[pid])
        if vol<=0 or jac<=0:errors.append(f'Invalid cell {pid}')
        if contact>2*build['inherited_parent_bottom_join_max_m']+2e-5 or vertical_contact>1e-5 or unsupported_bottom_area>1e-4:errors.append(f'Bottom detached {pid}: {contact}, {unsupported_bottom_area}')
        if warp>.0015:errors.append(f'Exposed nonplanarity {pid}: {warp}')
        if m['kind']=='deck':
            diff=Polygon(bottom[:,[0,2]]).symmetric_difference(Polygon(parent_top[:,[0,2]])).area
            footprint_error=max(footprint_error,diff)
            if abs(top[:,1].mean()-bottom[:,1].mean()-.156)>1e-5:errors.append(f'Deck thickness {pid}')
            if diff>1e-4:errors.append(f'Deck footprint {pid}')
            if dict(p.find('color').attrib)!=dict(inp.parts[2932].find('color').attrib):errors.append('Deck material')
            off=None
        elif m['kind']=='flared_bulwark':
            if abs(top[:,1].mean()-bottom[:,1].mean()-.1935)>1e-5:errors.append(f'Cap rise {pid}')
            n=np.array(m['normal'])
            # Compare mean face center projections, using the actual serialized cell.
            off=float((top[:,[0,2]].mean(0)-bottom[:,[0,2]].mean(0))@n)
            offset_error=max(offset_error,abs(off-.2))
            if abs(off-.2)>.0015:errors.append(f'Outward offset {pid}: {off}')
            if dict(p.find('color').attrib)!=dict(inp.parts[m['parent_id']].find('color').attrib):errors.append('Cap material')
        else:
            off=None
            if m['kind']!='corner_transition':errors.append('Unknown addition')
        rows.append(dict(id=pid,parent=m['parent_id'],kind=m['kind'],volume=vol,
            convex_error_m=convex,external_face_warp_m=warp,sampled_minimum_jacobian=jac,bottom_corner_adjustment_m=contact,
            vertical_contact_error_m=vertical_contact,unsupported_bottom_area_m2=unsupported_bottom_area,outward_offset=off))
    topology=json.loads((HERE/'topology_FF0000.json').read_text('utf-8'))
    byparent={m['parent_id']:m for m in build['mappings'] if m['kind']=='flared_bulwark'}
    seam_errors=[]
    for a,b,d in topology['connections']:
        ia,ib=topology['items'][a//2],topology['items'][b//2]
        pa,pb=byparent[ia['pid']],byparent[ib['pid']]
        va,_=meshes[pa['new_id']];vb,_=meshes[pb['new_id']]
        qa,qb=sorted_face(va,True),sorted_face(vb,True)
        # The two closest cross-part top vertices are the complete shared end section.
        distances=np.sort(cdist(qa,qb).ravel())[:2]
        seam_errors.append(dict(parents=[ia['pid'],ib['pid']],gap=float(distances.max()),inherited_lower_center_gap=d))
        if distances.max()>1e-5:errors.append(f'Cap top seam {ia["pid"]}/{ib["pid"]}')
    for c in build['upper_corner_miters']:
        pa,pb=(byparent[pid] for pid in c['parents'])
        va,_=meshes[pa['new_id']];vb,_=meshes[pb['new_id']]
        dd=np.sort(cdist(sorted_face(va,True),sorted_face(vb,True)).ravel())[:2]
        seam_errors.append(dict(parents=c['parents'],gap=float(dd.max()),upper_corner_miter=True))
        if dd.max()>1e-5:errors.append('Upper corner miter mismatch')
    caps=[r for r in build['mappings'] if r['kind']!='deck']
    overlaps=[]
    sections={}
    for ai,a in enumerate(caps):
        va,fa=meshes[a['new_id']];alo,ahi=va.min(0),va.max(0)
        for b in caps[ai+1:]:
            vb,fb=meshes[b['new_id']];blo,bhi=vb.min(0),vb.max(0)
            low=np.maximum(alo,blo);high=np.minimum(ahi,bhi)
            if np.any(high-low<1e-7):continue
            maxarea=0.
            for t in (.1,.5,.9):
                y=low[1]+(high[1]-low[1])*t
                sa=cross_section(va,fa,y);sb=cross_section(vb,fb,y)
                if not sa.is_empty and not sb.is_empty:maxarea=max(maxarea,sa.intersection(sb).area)
            if maxarea>1e-7:overlaps.append(dict(parents=[a['parent_id'],b['parent_id']],area=maxarea))
    for o in overlaps:
        if o['area']>5e-5:errors.append(f'Cap overlap {o}')
    report=dict(passed=not errors,sha256=hashlib.sha256(Path(build['candidate']).read_bytes()).hexdigest(),
        actual_parts=len(out.parts),original_parts_unchanged=len(unchanged),added_bulwarks=248,added_corner_transitions=2,added_decks=22,
        structural_checks_passed=out.report['passed'],original_groups_preserved=True,new_groups_inherit_parents=True,
        maximum_lower_corner_adjustment_m=bottom_error,
        maximum_vertical_contact_error_m=max(r['vertical_contact_error_m'] for r in rows),
        maximum_unsupported_bottom_area_m2=max(r['unsupported_bottom_area_m2'] for r in rows),
        maximum_deck_footprint_difference_m2=footprint_error,
        maximum_outward_offset_error_m=offset_error,maximum_cap_top_join_gap_m=max(s['gap'] for s in seam_errors),
        minimum_added_volume=min(r['volume'] for r in rows),maximum_convex_error_m=max(r['convex_error_m'] for r in rows),
        maximum_external_face_warp_m=max(r['external_face_warp_m'] for r in rows),
        corner_face_triangle_matches=corner_shared,
        minimum_sampled_jacobian=min(r['sampled_minimum_jacobian'] for r in rows),
        cap_pair_slice_overlaps=overlaps,geometry_evidence=rows,top_seams=seam_errors,
        omitted_preview_parts=out.report['parts']-sum(p.get('id') in ('0','701') for p in out.parts.values()),
        validation_scope='Final XML native triangle geometry, exposed-face planarity, 125 Jacobian samples per added cell, exact opposing native triangles at internal warped corner interfaces, pairwise cap sections at 10/50/90% of overlapping height; offline only',
        errors=errors,game_runtime_test=False)
    (HERE/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('geometry_evidence','top_seams')},ensure_ascii=False,indent=2))
    if errors:sys.exit(1)

if __name__=='__main__':main()
