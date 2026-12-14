from collections import Counter
import json

from refit import *
from build import JAC, JAC_SIGN, sha
from orth_verify import actual_section, polygons
from scipy.spatial import cKDTree
from shapely.geometry import Polygon
from verify import surface_nearest


def visible_width(tris, y, z):
    return roof_heights(tris[:,:,[1,0,2]],np.c_[y,np.zeros_like(y),z])


def exterior(t, lo, hi):
    return t[(t[:,:,2].max(1)>=lo)&(t[:,:,2].min(1)<=hi)]


def section_metrics(w):
    result=[]
    coords=np.r_[np.linspace(-75.1,-49.9,53),np.linspace(39.9,70.1,54),
                 np.linspace(70.1,106.85,78),-50.001,-49.999,69.999,70.001]
    for z in coords:
        raw, _, unresolved=actual_section(w,z)
        sections=sorted(polygons(raw.buffer(.00050).buffer(-.00050)),key=lambda p:-p.area)
        void=max([Polygon(h).area for s in sections for h in s.interiors],default=0.)
        fragments=sum(s.area for s in sections[1:])
        result.append(dict(z_m=float(z),largest_void_m2=void,secondary_material_m2=fragments,
                           degenerate_slices=unresolved))
    return result


def span_points(ring):
    return np.array([(1-k)*a+k*b for a,b in zip(ring,ring[1:]) for k in np.linspace(0,1,17)])


def seam_samples(v, records):
    kept=v[:-len(records)]
    new=v[-len(records):]
    zones=np.array([p.region for p in records])
    after=new[zones=='Aft transition']
    aft0=np.r_[after[0,6:7],after[:12,4]]
    keel=new[zones=='Aft keel taper']
    aft1=np.r_[keel[-3,2:3],keel[-3:,0],after[-9:,0]]
    checks={}
    pairings=[('aft formers / aft hull',aft0,kept[(kept[:,:,2].max(1)<-74.2)&(kept[:,:,2].min(1)>-81)]),
              ('aft formers / midbody',aft1,kept[(kept[:,:,2].min(1)>=-50.0001)&(kept[:,:,2].min(1)<-48)])]
    for name,ring,shell in pairings:
        pts=span_points(ring)
        q=np.r_[pts,pts*MIRROR]
        checks[name]=surface_nearest(shell[:,F].reshape(-1,3,3),q)
    bow=new[zones=='Bow formers']
    body_relief=new[zones=='Forebody chine']
    # Find the two continuous side rails on the coarse neighboring formers.
    rail=np.array([bow[i*16+j,ids] for i in range(7) for j,ids in [(14,[0,4]),(15,[2,6])]])
    q=body_relief.reshape(-1,3)
    pairs=rail[:,1]-rail[:,0]
    off=q[:,None]-rail[None,:,0]
    fraction=np.clip((off*pairs).sum(2)/(pairs*pairs).sum(1),0.,1.)
    d=np.linalg.norm(off-fraction[:,:,None]*pairs,axis=2)
    use=d.min(1)<.00008
    candidates=q[use]
    assert len(candidates)>40
    checks['fine bow chine / coarse formers']=surface_nearest(
        bow[:,F[6:8]].reshape(-1,3,3),candidates)
    assert max(r['max_m'] for r in checks.values())<=.001,checks
    return checks


def metrics(path, records, removed, v0):
    parts,v,colors=load(path)
    assert len(parts)==1200==len(set(p.get('instanceId') for p in parts))
    assert all(p.get('id')=='701' for p in parts)
    validated=ET.parse(path).find('ship/partGroups')
    all_refs = [int(i) for g in validated for i in g.get('ids').split(',')]
    assert set(all_refs)=={int(p.get('instanceId')) for p in parts}
    assert all(int(g.get('primary')) in {int(i) for i in g.get('ids').split(',')} for g in validated)
    abcd=normals(v[:,F[:2]]).sum(1)[:,2]
    delta=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    volumes=np.array([native.volume(w,F) for w in v])
    jac=np.linalg.det(JAC @ v[:,None]) * JAC_SIGN
    assert np.all(abcd>0) and np.all(delta>0) and np.all(volumes>0)
    assert np.all(jac[-len(records):].min(1)>=-1e-9)
    # Cross-check Unity single-precision world coordinates with the generic
    # transform decoder used for arbitrary save positions, scales and rotations.
    transform=np.array([native.mesh(p)[0] for p in parts])
    assert np.linalg.norm(transform-v,axis=2).max()<.001
    planned=np.r_[v[:-len(records)],np.array([r.vertices for r in records])]
    drift=np.linalg.norm(planned-v,axis=2)
    pairs=cKDTree(planned.reshape(-1,3)).query_pairs(.0001,output_type='ndarray')
    pairs=pairs[pairs[:,0]//8!=pairs[:,1]//8]
    worlds=v.reshape(-1,3)
    seam=np.linalg.norm(worlds[pairs[:,0]]-worlds[pairs[:,1]],axis=1)
    assert seam.max()<=.001
    joins=seam_samples(v,records)
    colors=np.array(colors)
    black=v[colors==BASE_PAINT[1]]
    assert np.allclose([black[:,:,1].min(),black[:,:,1].max()],[0,.75],atol=1e-6)
    sections=section_metrics(v[colors!=DECK_COLOR])
    assert max(r['largest_void_m2'] for r in sections)<.00001
    assert max(r['secondary_material_m2'] for r in sections)<.00001
    print('Fold suspects',[(p.get('instanceId'),c,float(j.min()),w.mean(0).round(3).tolist())
                           for p,j,c,w in zip(parts,jac,colors,v) if j.min()< -1e-9][:50])
    print('Sections', sorted(sections,key=lambda x:-x['largest_void_m2'])[:3],
          sorted(sections,key=lambda x:-x['secondary_material_m2'])[:3])
    t0=v0[:,F].reshape(-1,3,3)
    t1=v[colors!=DECK_COLOR][:,F].reshape(-1,3,3)
    ts=SourceHull().tris
    stats={}
    definitions=[
        ('Aft underwater',[-74.,-50.1],[-6.6,-.05]),
        ('Forward underwater',[70.05,100.4],[-6.65,-.05]),
        ('Bow above waterline',[70.05,102.5],[.78,2.25]),
        ('Red chine amidships',[40.01,69.99],[2.75,6.55]),
        ('Red chine forebody',[70.01,102.5],[3.7,5.7])]
    for name,zs,ys in definitions:
        z,y=np.meshgrid(np.linspace(*zs,121),np.linspace(*ys,53))
        z,y=z.ravel(),y.ravel()
        meshes=[exterior(t,*zs) for t in [ts,t0,t1]]
        widths=[np.concatenate([visible_width(t,a,b) for a,b in zip(np.array_split(y,32),np.array_split(z,32))]) for t in meshes]
        use=np.isfinite(widths).all(0)&(widths[0]>=.035)
        before=np.abs(widths[1][use]-widths[0][use])
        after=np.abs(widths[2][use]-widths[0][use])
        stats[name]={'samples':int(use.sum()),'before_p95_m':float(np.percentile(before,95)),
                     'after_p95_m':float(np.percentile(after,95)), 'after_max_m':float(after.max())}
        print(name, stats[name])
    surf=v[colors!=DECK_COLOR][:,F].reshape(-1,3,3)
    wood=v[colors==DECK_COLOR]
    skin_n=normals(surf)
    roof = surf[(skin_n[:,1]>.95*np.linalg.norm(skin_n,axis=1))&(surf[:,:,1].min(1)>4.93)]
    roof_area=np.linalg.norm(normals(roof),axis=1)/2
    roof=roof[roof_area>.002]
    b=np.array([(i/10.,j/10.,1-(i+j)/10.) for i in range(1,9) for j in range(1,10-i)])
    pts=(b@roof).reshape(-1,3)
    skymesh=surf[normals(surf)[:,1]>1e-8]
    woodmesh=wood[:,F[8:10]].reshape(-1,3,3)
    def height_samples(t,loc):
        return np.concatenate([roof_heights(t,x) for x in np.array_split(loc,max(1,len(loc)//325))])
    top=height_samples(skymesh,pts)
    tested=pts[top-pts[:,1] <.0005]
    wood_high=height_samples(woodmesh,tested)
    rim_samples=tested[wood_high<tested[:,1]+.001]
    deck_results=[]
    for p in wood:
        assert np.ptp(p[:4,2])<1e-5 and np.ptp(p[4:,2])<1e-5
        points=(b@p[F[8:10]]).reshape(-1,3)
        in_z=(roof[:,:,2].max(1)>p[:,2].min())&(roof[:,:,2].min(1)<p[:,2].max())
        in_y=roof[:,:,1].max(1)<=p[:,1].max()+.7
        support=roof_heights(roof[in_z&in_y],points)
        sky=roof_heights(skymesh,points)
        top_clearance=points[:,1]-support
        exposed=sky < points[:,1]+.7
        if exposed.any():
            d=top_clearance[exposed]
            deck_results.append((len(d),float(d.min()),float(d.max())))
    print('Deck samples along all exposed top profiles',len(tested),
          'outside inset wood',len(rim_samples),'deck panel sampled clearances',min(r[1] for r in deck_results),
          max(r[2] for r in deck_results))
    assert min(r[1] for r in deck_results)>-.001
    assert max(r[2] for r in deck_results)<.24
    print('Quantization',drift.max(),'seam',seam.max())
    return {
        'parts':len(v),'regions':dict(Counter(r.region for r in records)), 'source_sha256':sha(SOURCE_OBJ),
        'input_sha256':sha(INPUT),'output_sha256':sha(path),'abcd_forward_verified':int((abcd>0).sum()),
        'least_front_to_rear_delta_z_m':float(delta.min()),'positive_volume_count':int((volumes>0).sum()),
        'new_folds_sampled':int((jac[-len(records):].min(1)<-1e-9).sum()),
        'baseline_folds_sampled_in_kept_parts':int((jac[:-len(records)].min(1)<-1e-9).sum()),
        'shared_world_vertex_pairs':int(len(pairs)),'max_shared_corner_error_m':float(seam.max()),
        'max_xml_vertex_round_trip_error_m':float(drift.max()),'waterline_y_m':[0.,.75],
        'repair_seam_samples':joins,'deck_trapezoid_count':len(wood),'deck_samples_at_visible_profiles':len(tested),
        'deck_profile_samples_outside_wood_inset':len(rim_samples),
        'deck_support_samples':sum(r[0] for r in deck_results),
        'min_deck_sample_relief_m':min(r[1] for r in deck_results),
        'max_deck_sample_relief_m':max(r[2] for r in deck_results),
        'cross_sections':sections,'lateral_obj_fit':stats,'replaced_input_instance_ids':sorted(map(int,removed)),
        'game_load_verified':False
    }


if __name__=='__main__':
    p,v,c,records,removed=main()
    out=metrics(CANDIDATE,records,removed,v)
    (D/'Verification.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
