from collections import defaultdict
import json

from check_and_snap import D,TARGET,SOURCE,TOLERANCE,digest,parse,save,group_map,local_meshes,np,ng
from shapely.geometry import Polygon, Point, box
from shapely import STRtree, union_all, contains_xy


def faces_of(v,f):
    t=v[f].reshape(6,2,3,3)
    nor=np.cross(t[:,:,1]-t[:,:,0],t[:,:,2]-t[:,:,0]).sum(1)
    q=np.linalg.norm(nor,axis=1)
    n=np.divide(nor,q[:,None],out=np.zeros_like(nor),where=q[:,None]>1e-12)
    return t,n,q


def projection(t):
    w=[Polygon(p[:,:2]) for p in t if abs(np.linalg.det((p[1:,:2]-p[0,:2])))>1e-10]
    return union_all(w)


def values_at(point,t):
    out=[]
    for a,b,d in t:
        c=point-a[:2];m=(b-a)[:2];p=(d-a)[:2]
        det=m[0]*p[1]-m[1]*p[0]
        if abs(det)<1e-11:
            continue
        u=(c[0]*p[1]-c[1]*p[0])/det
        v=(m[0]*c[1]-m[1]*c[0])/det
        if u>=-1e-7 and v>=-1e-7 and u+v<=1+1e-7:
            out.append(float(a[2]+u*(b[2]-a[2])+v*(d[2]-a[2])))
    return out


def near_seat_candidates(report,geometry):
    mats={}
    families=defaultdict(list)
    for row in report['nearby_edges_more_than_tolerance']:
        ids=row['parts']
        if row['matched_edges']<2:
            continue
        tf=[]
        for i in ids:
            if i not in mats:
                mats[i]=faces_of(*geometry[i])
            tf.append(mats[i])
        (a,an,aa),(b,bn,ba)=tf
        for i,j in np.argwhere((an@bn.T<-.954)&(aa[:,None]>.00012)&(ba[None,:]>.00012)):
            av=a[i].reshape(-1,3);bv=b[j].reshape(-1,3)
            n=an[i]-bn[j];n/=np.linalg.norm(n)
            normal=a[i].mean(axis=(0,1))
            cross_gap=(bv.mean(0)-normal)@n
            if not -.030<cross_gap<.043:
                continue
            # Reject opposing surfaces at unrelated levels or at the far side
            # of an adjacent rib. The smaller projected face needs a matching span.
            if np.any(av.min(0)>bv.max(0)+.040) or np.any(bv.min(0)>av.max(0)+.040):
                continue
            u=np.eye(3)[np.argmin(abs(n))];u-=n*(u@n);u/=np.linalg.norm(u)
            w=np.cross(n,u);frame=np.column_stack([u,w,n])
            a2=(a[i]-normal)@frame;b2=(b[j]-normal)@frame
            x=projection(a2);y=projection(b2)
            if x.area<=1e-9 or y.area<=1e-9:
                continue
            overlap=x.intersection(y)
            if overlap.area<max(.0001,.40*min(x.area,y.area)):
                continue
            patch=max((p for p in getattr(overlap,'geoms',[overlap]) if p.geom_type=='Polygon'),key=lambda p:p.area,default=None)
            if not patch or patch.area<.0001:
                continue
            mid=np.asarray(patch.representative_point().coords[0]);outline=np.asarray(patch.exterior.coords)[:-1]
            q=np.vstack([mid,*(.76*outline+.24*mid),*(.91*outline+.09*mid)])
            sample=[]
            for p in q:
                hi,lo=values_at(p,a2),values_at(p,b2)
                if lo and hi:
                    gap=min(lo)-max(hi)
                    xyz=normal+frame@np.r_[p,(min(lo)+max(hi))*.5]
                    sample.append((gap,xyz))
            if sample:
                families[tuple(ids)].append(dict(faces=[int(i),int(j)],gap=sample,coincident_area_m2=float(overlap.area),
                           area_ratio=float(overlap.area/min(x.area,y.area))))
    return families


class SideVisibility:
    def __init__(self, meshes):
        self.data=[];regions=[]
        for i,(v,f) in meshes.items():
            lo=v.min(0);hi=v.max(0)
            if hi[1]-lo[1]<1e-6 or hi[2]-lo[2]<1e-6:
                continue
            regions.append(box(lo[1]-1e-8,lo[2]-1e-8,hi[1]+1e-8,hi[2]+1e-8))
            self.data.append((i,v,f,lo,hi))
        self.tree=STRtree(regions)
        self.tri_cache={}

    def visible(self,p,side,skip=()):
        q=p[[1,2]];raw=Point(q)
        d=side*p[0]
        for j in self.tree.query(raw):
            i,v,f,lo,hi=self.data[j]
            if i in skip or side*(hi[0] if side==1 else lo[0])<=d+.00015:
                continue
            if i not in self.tri_cache:
                t=v[f];pl=t[:,:,[1,2]]
                self.tri_cache[i]=(pl.min(1),pl.max(1),t)
            minima,maxima,t=self.tri_cache[i]
            eligible=np.all((minima<=q+1e-8)&(maxima>=q-1e-8),axis=1)
            vals=values_at(q,t[eligible][:,:,[1,2,0]])
            if vals and max(side*x for x in vals)>d+.00015:
                return False
        return True


def audit_gaps(report,geo,groups):
    potential=near_seat_candidates(report,geo)
    shell=SideVisibility(geo)
    assembled=[];openings=[];unseen_lips=[]
    for ids,adj in potential.items():
        for data in adj:
            peaks=sorted((p for p in data['gap'] if p[0]>TOLERANCE),key=lambda p:-p[0])
            region=sorted(set().union(*(groups[i] for i in ids)))
            if not peaks:
                continue
            result=dict(parts=list(ids),groups=region,gap_mm=float(peaks[0][0]*1000),
                        position=peaks[0][1].tolist(),covered_face_m2=data['coincident_area_m2'])
            # The pair themselves are considered as occluders. This prevents
            # staggered joints under lap plates from being marked as an opening.
            vis=[(h,p) for h,p in peaks if shell.visible(p,1 if p[0]>=0 else -1)]
            if vis:
                result['visible_gap_mm']=float(vis[0][0]*1000);result['visible_xyz']=vis[0][1].tolist()
                openings.append(result)
            else:
                unseen_lips.append(result)
            assembled.append(result)
    return dict(compared_pairing_faces=sum(map(len,potential.values())),shared_part_pairs=len(potential),
                plausible_separation_above_tolerance=len(assembled),
                visible_by_sample=sorted(openings,key=lambda p:-p['visible_gap_mm']),
                covered_along_side_view_count=len(unseen_lips),
                largest_covered=sorted(unseen_lips,key=lambda p:-p['gap_mm'])[:12])


def main():
    root,by=parse(TARGET);mesh={i:(v,f) for i,v,f in local_meshes(by)}
    report=json.loads((D/'snap_report.json').read_text('utf8'))
    assert digest(TARGET)==report['candidate_sha256']
    status=audit_gaps(report,mesh,group_map(root))
    status['candidate_sha256']=report['candidate_sha256']
    save('surface_joints.json',status)
    visible=status.pop('visible_by_sample');status.pop('largest_covered')
    print(status)
    print('visible (up to 15)',len(visible),visible[:15])


if __name__=='__main__':
    main()
