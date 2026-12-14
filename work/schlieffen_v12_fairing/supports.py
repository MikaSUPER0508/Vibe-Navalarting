import numpy as np

from edit import HULL, WATER, ng, unit


def faces():
    return [np.unique(f) for f in ng.F.reshape(6,2,3)]


def chosen_root(v, axis):
    groups=faces()
    rank=[v[f,1].mean() if axis==1 else -abs(v[f,0].mean()) for f in groups]
    root=groups[np.argmax(rank)]
    foot=np.array(sorted(set(range(8))-set(root)))
    return root,foot


def root_points(nodes):
    # Test the whole finite end face on a bilinear grid, including four corners.
    m=nodes.mean(0)
    _,_,r=np.linalg.svd(nodes-m)
    co=(nodes-m) @ r[:2].T
    seq=np.argsort(np.arctan2(co[:,1],co[:,0]))
    a,b,c,d=nodes[seq]
    return np.array([(1-u)*(1-v)*a+u*(1-v)*b+u*v*c+(1-u)*v*d
                      for u in np.linspace(0.0,1.,5) for v in np.linspace(0.,1.,5)])


def hull_triangles(edit):
    t=[]
    for g in (HULL,WATER):
        for i in edit.groups[g]:
            if i not in edit.deleted:
                mesh=ng.mesh(edit.modified[i]) if i in edit.modified else edit.meshes[i]
                v,f=mesh
                t.append(v[f])
    for g,role,p in edit.new.values():
        if g in (HULL,WATER):
            v,f=ng.mesh(p)
            t.append(v[f])
    return np.concatenate(t)


def penetration(points, t):
    result=[]
    for q in points:
        local=t[((t[:,:,2].min(1)<=q[2]+.000001)&(t[:,:,2].max(1)>=q[2]-.000001)
                &(t[:,:,1].min(1)<=q[1]+.000001)&(t[:,:,1].max(1)>=q[1]-.000001))]
        hits=ng.ray_hits(np.array([-25.,q[1],q[2]]),[1.,0.,0.],local)-25.
        result.append(min(q[0]-hits.min(),hits.max()-q[0]) if len(hits) else -100.)
    return np.asarray(result)


def connect(edit):
    hull=hull_triangles(edit)
    evidence=[]
    for i in edit.groups["推进轴系"]:
        if edit.parts[i].get("id")!="701":
            continue
        v=edit.meshes[i][0].copy()
        axis=1 if np.ptp(v[:,1])>2.5 else 0
        root,foot=chosen_root(v,axis)
        forward=unit(v[root].mean(0)-v[foot].mean(0))
        t=hull[(hull[:,:,2].min(1)<v[:,2].max()+3.5)&(hull[:,:,2].max(1)>v[:,2].min()-3.5)]
        probe=root_points(v[root])
        before=float(penetration(probe,t).min())
        if before>=.075:
            evidence.append({"instance":i,"before_m":before,"after_m":before,"added_m":0.})
            continue
        for dist in np.arange(.025,3.6,.025):
            off=forward*dist
            after=float(penetration(probe+off,t).min())
            if after>=.10:
                v[root]+=off
                edit.change(i,v)
                evidence.append({"instance":i,"before_m":before,"after_m":after,"added_m":float(dist)})
                break
        else:
            # A nearly transverse strut can pass below the keel on its old axis.
            # Keep the socket end and raise only the inboard attachment face.
            for dist in np.arange(.025,3.1,.025):
                off=np.array([0.,dist,0.])
                after=float(penetration(probe+off,t).min())
                if after>=.10:
                    v[root]+=off
                    edit.change(i,v)
                    evidence.append({"instance":i,"before_m":before,"after_m":after,"added_m":float(dist)})
                    break
            else:
                raise ValueError(("support cannot reach hull",i,before))
    edit.plan["shaft_supports"]=evidence