import numpy as np
from scipy.spatial import cKDTree
from survey import cut

def segment_distance(q,segments):
    start=segments[:,0]
    delta=segments[:,1]-start
    l2=np.einsum('ij,ij->i',delta,delta)
    residual=q[:,None,:]-start
    t=np.einsum('pqi,qi->pq',residual,delta)/np.maximum(l2,1e-24)
    return np.linalg.norm(residual-np.clip(t,0,1)[:,:,None]*delta,axis=2).min(1)

def profile_samples(segments):
    return np.concatenate([a+(b-a)*np.linspace(0,1,max(2,int(np.linalg.norm(b-a)/.009)))[:,None]
                           for a,b in segments])

def joint_samples(hull,groups,source,aft,fore,tolerance):
    end_mask=np.isin(groups,['甲板','反曲艉底与艉封口','艏柱与锚窝','舷侧锚窝'])
    center_mask=np.isin(groups,['甲板','船壳放样'])
    reports=[]
    for z,direction in ((aft,-1),(fore,1)):
        outside_z=z+direction*.00001
        loft_z=z-direction*.00001
        reference,_=cut(source,outside_z)
        outside,_=cut(hull[end_mask],outside_z)
        inside,_=cut(hull[center_mask],loft_z)
        q=profile_samples(reference)
        # World-space distances retain the 20-micrometre sliced-plane offset.
        ext=segment_distance(q,outside)
        inter=segment_distance(q,inside)
        combined=ext+inter
        assert combined.max()<=tolerance,(z,float(combined.max()))
        reports.append({'station_z':z,'samples':len(q),'outer_to_shared_source_m':float(ext.max()),
                        'loft_to_shared_source_m':float(inter.max()),
                        'sampled_world_space_gap_bound_m':float(combined.max())})
    return reports

def interior_frames(vertices,station_values,tolerance):
    frames=[]
    meanz=vertices[:,:,2].mean(1)
    for z in station_values[1:-1]:
        lo=vertices[meanz<z].reshape(-1,3)
        hi=vertices[meanz>z].reshape(-1,3)
        left=np.unique(lo[abs(lo[:,2]-z)<.000025],axis=0)
        right=np.unique(hi[abs(hi[:,2]-z)<.000025],axis=0)
        assert len(left) and len(right),(z,left,right)
        dl=cKDTree(right).query(left)[0]
        dr=cKDTree(left).query(right)[0]
        gap=float(max(dl.max(),dr.max()))
        assert gap<=tolerance,(z,gap)
        frames.append({'station_z':float(z),'matched_vertices':len(left),'max_vertex_gap_m':gap})
    return frames

