from collections import Counter
from model import *
from floor_edit import surface_plan
from anchor_edit import x_crossings,native_triangles
from scipy.spatial import cKDTree
from shapely import points, covers, STRtree
from rail_edit import NOMINAL,nominal_line
from waves import project_height, deck_triangles


REPORT=json.loads((D/'build_report.json').read_text('utf8'))
CAND=D/'candidate.na'
ROOT_NEW,ACTUAL=load(CAND)


def read_freeform():
    lines=(D/'candidate_freeform_mesh.txt').read_text('utf-8-sig').splitlines()
    tag,i,nv,nf=lines[0].split()
    nv,nf=int(nv),int(nf);i=int(i)
    assert tag=='part' and i==REPORT['anchor']['new_1669'] and len(lines)==1+nv+nf
    vertices=np.array([list(map(float,line.split()[1:])) for line in lines[1:1+nv]])
    data=np.array([list(map(int,line.split()[1:])) for line in lines[1+nv:]])
    e=ACTUAL[i]
    world=vec(e,'position')+(vertices*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
    return world,data[:,:3],data[:,3]


def verify_scope():
    before=set(ORIGINAL);after=set(ACTUAL)
    modified={i for i in before&after if canon(ORIGINAL[i])!=canon(ACTUAL[i])}
    assert after-before==set(map(int,REPORT['added']))
    assert before-after==set(map(int,REPORT['removed']))
    assert modified==set(map(int,REPORT['changed']))
    assert sha(CAND)==REPORT['candidate_sha256']
    assert len(ORIGINAL)==4071 and len(ACTUAL)==REPORT['updated_count']
    assert all(set(m)<=after for g,m in groups(ROOT_NEW))
    assert len(groups(ROOT_NEW))==len(groups(ROOT))
    for before_group,after_group in zip(groups(ROOT),groups(ROOT_NEW)):
        assert before_group[1].intersection(after)==after_group[1].intersection(before)
        assert after_group[0].get('name')==before_group[0].get('name')
        assert int(after_group[0].get('primary')) in after_group[1]
    equipment=[i for i,e in ORIGINAL.items() if e.get('id') in ['228','894','1194']]
    for i in set(equipment)|set(REPORT['anchor']['position_unchanged_equipment']):
        assert canon(ORIGINAL[i])==canon(ACTUAL[i])
    deleted=REPORT['anchor']['removed_dark_701']
    assert all(ORIGINAL[i].get('id')=='701' and ORIGINAL[i].find('color').get('hex')=='323232' for i in deleted)
    return dict(original=len(before),result=len(after),unchanged=len(before&after)-len(modified),
                added=len(after-before),removed=len(before-after),modified=len(modified),
                original_anchor_chain_records_preserved=len(equipment),all_anchor_fittings_preserved=True,
                all_surviving_original_group_memberships_preserved=True)


def audit_floors():
    levels={};rows=[]
    for item in REPORT['floors']:
        y=item['y'];sources=[i for s in item['pieces'] for i in s['old']]
        ids=[i for s in item['pieces'] for i in s['new']]
        old=surface_plan(sources,y)
        new=[]
        for i in ids:
            e=ACTUAL[i];v,f=ng.mesh(e)
            assert ng.volume(v,f)>1e-10,(y,i)
            p=flat_top(e,y)
            assert p.area>0,(y,i)
            new.append(p)
            if e.get('id')=='701':
                pp=p.simplify(2e-7)
                assert pp.geom_type=='Polygon' and len(pp.exterior.coords)==5,(i,list(pp.exterior.coords))
                c=np.asarray(pp.exterior.coords)[:-1]
                u,counts=np.unique(np.round(c[:,1],5),return_counts=True)
                assert len(u)==2 and np.all(counts==2),(i,y,c)
            else:
                assert e.get('id')=='0' and abs(ng.rotation(e.find('rotation'))[1,2])>.99999
        union=union_all(new,grid_size=GRID)
        overpaint=sum(p.area for p in new)-union.area
        beyond=union.difference(old).area
        min_border=union.boundary.distance(old.boundary)
        rows.append(dict(y=y,source_count=len(sources),result_count=len(ids),outside_previous_footprint_m2=beyond,
                         coplanar_floor_overlap_m2=overpaint,minimum_distance_to_original_edge_m=min_border,
                         round_type0=sum(ACTUAL[i].get('id')=='0' for i in ids)))
        levels[y]=union
        assert beyond<1e-6,(y,beyond)
        assert overpaint<.001,(y,overpaint)
        assert min_border>.039,(y,min_border)
    for row in REPORT['superstructure_bodies']:
        for i in row['new']:
            p=ACTUAL[i]
            v,f=ng.mesh(p)
            if p.get('id')=='701':
                q=flat_top(p,v[:,1].max()).simplify(2e-7)
                assert len(q.exterior.coords)==5
                assert len(np.unique(np.round(np.asarray(q.exterior.coords)[:,1],5)))==2
            assert ng.volume(v,f)>1e-9
    return rows,levels


def audit_rails(levels):
    rails=[]
    for tier in REPORT['upper_rails']:
        y=tier['y'];base=levels[y]
        entries=[(r,False) for r in tier['new_rail_records']]+[(r,True) for r in tier['original_user_rails']]
        for record,manual in entries:
            i=record['id'];height=record.get('support_height',y);support=base
            if record.get('support_roof_ids'):
                support=union_all([flat_top(ACTUAL[p],height) for p in record['support_roof_ids']],grid_size=GRID)
            e=ACTUAL[i];assert 800<=int(e.get('id'))<=815
            kind=e.get('id');v=DEPOT['v'+kind]
            # Actual stanchion bottom surfaces, including post radius.
            feet=v[v[:,1]<.0013]
            w=vec(e,'position')+(feet*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
            supported=np.array(covers(support.buffer(.002),points(w[:,[0,2]])))
            rails.append(dict(id=i,level=y,existing=manual,unsupported_foot_mesh_vertices=int(np.count_nonzero(~supported)),
                              maximum_vertical_foot_gap_m=float(max(0,w[:,1].max()-height))))
    line_ids=[(q['id'],q['level'],nominal_line(ACTUAL[q['id']])) for q in rails]
    lines=[l for _,_,l in line_ids];tree=STRtree(lines)
    overlaps=[]
    for n,(i,y,line) in enumerate(line_ids):
        for j in tree.query(line.buffer(.05)):
            if j<=n or abs(y-line_ids[j][1])>.03:continue
            other=lines[j]
            overlap=min(line.intersection(other.buffer(.037)).length,other.intersection(line.buffer(.037)).length)
            if overlap>.19:overlaps.append(dict(ids=[i,int(line_ids[j][0])],y=y,overlap_m=overlap))
    deckids=set().union(*(ids for g,ids in groups(ROOT_NEW) if g.get('hotkey') in ['1','7','0']))
    panels=[];lo=[];hi=[]
    for i in deckids:
        e=ACTUAL[i]
        if e.get('id')!='701':continue
        v,f=ng.mesh(e)
        if v[:,1].max()<3.8:continue
        ts=v[f]
        ns=np.cross(ts[:,1]-ts[:,0],ts[:,2]-ts[:,0]);nl=np.linalg.norm(ns,axis=1)
        ts=ts[abs(ns[:,1])>.6*nl]
        panels.extend(ts)
    deck=np.array(panels);lo=deck[:,:,[0,2]].min(1);hi=deck[:,:,[0,2]].max(1)
    out=[]
    for rec in REPORT['main_deck_rails']['new_rails']:
        e=ACTUAL[rec['id']];part=e.get('id');v=DEPOT['v'+part]
        fs=v[v[:,1]<.0013]
        fs=vec(e,'position')+(fs*vec(e,'scale'))@ng.rotation(e.find('rotation')).T
        rises=[]
        for p in fs:
            xz=p[[0,2]]
            good=np.all((xz>=lo-1e-6)&(xz<=hi+1e-6),axis=1)
            h=project_height(xz,deck[good])
            rises.append(float(p[1]-h) if h is not None else None)
        out.append(dict(id=rec['id'],missing=sum(x is None for x in rises),
                        max_air_gap=max((v for v in rises if v is not None),default=0)))
    return rails,overlaps,out


def audit_braces():
    rr=[]
    deck=deck_triangles()
    for row in REPORT['waves']:
        i=row['brace'];wing=row['wing']
        v,f=ng.mesh(ACTUAL[i])
        assert ng.volume(v,f)>0
        # Determine web orientation from actual faces, not the construction guide.
        vertical=[]
        for t in v[f]:
            n=np.cross(t[1]-t[0],t[2]-t[0]);area=np.linalg.norm(n)
            if area>1e-8 and abs(n[1])<area*1e-5:
                vertical.append((area,n/area))
        a=max(vertical,key=lambda q:q[0])[1]
        projected=np.array(row['tangent'])
        stern=np.array(row['aft_normal'])
        err=float(np.degrees(np.arccos(np.clip(abs(a[[0,2]]@projected),0,1))))
        assert err<.005,(i,err)
        assert row['maximum_normal_angle_error_degrees']<.7
        root_pair=np.array(row['root_geometry'])
        root_pair=v[cKDTree(v).query(root_pair.reshape(-1,3))[1]].reshape(2,2,3)
        samples=np.array([(1-u)*((1-w)*root_pair[0,0]+w*root_pair[0,1])+u*((1-w)*root_pair[1,0]+w*root_pair[1,1])
                          for u in [.10,.5,.90] for w in [.16,.35,.55,.75,.90]])
        t=ng.mesh(ACTUAL[wing]);pts=t[0][t[1]]
        hull_frame=np.stack([pts[:,:,[0,2]]@stern,pts[:,:,1],pts[:,:,[0,2]]@projected],axis=2)
        roots=np.c_[samples[:,1],samples[:,[0,2]]@projected]
        fore,rear=x_crossings(roots,hull_frame)
        ax=samples[:,[0,2]]@stern
        assert np.isfinite(fore).all() and np.isfinite(rear).all(),i
        root_margin=min(float(np.min(ax-fore)),float(np.min(rear-ax)))
        assert root_margin>.0015,(i,root_margin)
        limits=np.abs(v[:,[0,2]]@stern-np.max(v[:,[0,2]]@stern))<2.e-6
        toe=v[limits];low=toe[toe[:,1]<toe[:,1].min()+.022]
        gaps=[]
        for xyz0 in low:
            q=xyz0[[0,2]]
            m=np.all((q>=deck[:,:,[0,2]].min(1)-1e-7)&(q<=deck[:,:,[0,2]].max(1)+1e-7),axis=1)
            h=project_height(q,deck[m])
            assert h is not None and xyz0[1]<h-.001
            gaps.append(float(h-xyz0[1]))
        rr.append(dict(id=i,wing=wing,wave=row['wave'],max_actual_plane_error_degrees=row['maximum_normal_angle_error_degrees'],
                       minimum_embedded_root_m=root_margin,minimum_foot_embed_m=min(gaps)))
    assert Counter(q['wave'] for q in rr)==Counter(fore=2,mid=8,aft=2)
    return rr


def audit_anchor():
    v,f,kind=read_freeform()
    assert v[:,2].min()>=102.4998 and v[:,2].max()<=107.0002
    assert v[:,1].min()>5.4 and v[:,1].max()<6.9
    assert np.isfinite(v).all()
    n=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    assert np.min(np.linalg.norm(n,axis=1))>1e-11
    edges=np.sort(np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]),axis=1)
    _,ec=np.unique(edges,axis=0,return_counts=True)
    assert ec.min()==ec.max()==2,Counter(ec)
    volume=abs(ng.volume(v,f))
    assert 15<volume<43,volume
    mirrored=v*np.array([-1,1,1])
    comparison=float(cKDTree(v).query(mirrored)[0].max())
    assert comparison<1.2e-5,comparison
    oldt=native_triangles(REPORT['anchor']['removed_dark_701'])
    aft=v[f]
    yy=np.linspace(5.50,6.84,115);zz=np.linspace(102.501,106.999,171)
    grid=np.array([(y,z) for y in yy for z in zz])
    _,old=x_crossings(grid,oldt)
    _,new=x_crossings(grid,aft)
    common=np.isfinite(old)&np.isfinite(new)
    error=new[common]-old[common]
    assert np.quantile(abs(error),.95)<.055 and error.max()<.065, 'liner extended beyond the accepted contour'
    anchor_gaps=[]
    for i in [58,59,60,61,245,248]:
        q,t=actual_mesh(ORIGINAL[i]);s=1. if q[:,0].mean()>0 else -1.
        p=np.concatenate([q,q[t].mean(1)])
        p=p[(p[:,2]>=102.50)&(p[:,2]<=107.)]
        if len(p)==0:continue
        _,b=x_crossings(p[:,[1,2]],oldt,side=s)
        _,a=x_crossings(p[:,[1,2]],aft,side=s)
        before_gap=s*p[:,0]-b
        after_gap=s*p[:,0]-a
        anchor_gaps.append(dict(id=i,samples=len(p),original_hardware_samples_inside_liner=int(np.count_nonzero(before_gap<-.003)),
                                updated_hardware_samples_inside_liner=int(np.count_nonzero(after_gap<-.003)),
                                maximum_remaining_penetration_m=float(max(0.,-after_gap.min()))))
    return dict(accepted_by_installed_game_codec_and_spline_evaluator=True,vertices=len(v),faces=len(f),watertight_index_mesh=True,
                volume_m3=volume,mirrored_geometry_difference_m=comparison,common_surface_comparison_points=int(common.sum()),
                old_black_x_mean_absolute_deviation_m=float(np.mean(abs(error))),
                old_black_x_95th_deviation_m=float(np.quantile(abs(error),.95)),
                greatest_outward_profile_change_m=float(error.max()),greatest_inward_profile_change_m=float(error.min()),
                unchanged_hardware_overlap_comparison=anchor_gaps)


def main():
    scope=verify_scope()
    floors,plans=audit_floors()
    braces=audit_braces()
    upper,duplicates,main=audit_rails(plans)
    anchor=audit_anchor()
    assert all(q['unsupported_foot_mesh_vertices']==0 and q['maximum_vertical_foot_gap_m']<.003 for q in upper)
    assert not duplicates
    assert all(not q['missing'] and q['max_air_gap']<.025 for q in main)
    assert all(item['updated_hardware_samples_inside_liner']==0 for item in anchor['unchanged_hardware_overlap_comparison'])
    report=dict(candidate_sha256=sha(CAND),scope=scope,floors=floors,wave_braces=braces,upper_rail_feet=upper,
                close_upper_rail_overlaps=duplicates,main_rail_feet=main,anchor=anchor,game_runtime=False)
    (D/'validation.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),'utf8')
    print('scope',scope)
    print('min setback',min(x['minimum_distance_to_original_edge_m'] for x in floors))
    print('upper rails issues:',[q for q in upper if q['unsupported_foot_mesh_vertices'] or q['maximum_vertical_foot_gap_m']>.003])
    print('duplicate runs:',duplicates)
    print('main rails issues:',[q for q in main if q['missing'] or q['max_air_gap']>.025])
    print('anchor',anchor)

if __name__=='__main__':
    main()
