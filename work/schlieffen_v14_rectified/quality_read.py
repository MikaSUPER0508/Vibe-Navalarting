import numpy as np
from stage import *
from check_bow_exposure import visible
from hawse_obj import BowSurvey

def maxx(mesh, ids, yz):
    tri=np.concatenate([mesh[i][0][mesh[i][1]] for i in ids
        if abs(mesh[i][0][:,2].mean()-134.)<8. and np.ptp(mesh[i][0][:,2])<18. and mesh[i][0][:,0].max()>1.])
    ymin=tri[:,:,1:].min(1)
    ymax=tri[:,:,1:].max(1)
    out=[]
    for q in yz:
        use=((ymin<=q)&(ymax>=q)).all(1)
        d=ng.ray_hits(np.r_[12.,q],np.array([-1.,0.,0.]),tri[use])
        out.append(12.-d.min() if len(d) else np.nan)
    return np.array(out)

def shape(plan,before,after,groups0,groups1):
    mark=[int(i) for i,v in plan["marked_input"].items() if v=="FF0000"]
    polys=np.array([before[i][0] for i in mark])
    dims=polys[:,:,1:]
    yz=np.concatenate((dims.mean(1),np.linspace(dims.min(1),dims.max(1),7).reshape(-1,2)))
    yz=np.unique(yz.round(5),axis=0)
    x=BowSurvey().values(yz)
    samples=[maxx(m,g[HULL]+g[HAWSE]+g[RIM],yz) for m,g in ((before,groups0),(after,groups1))]
    ok=np.isfinite(x)&np.isfinite(samples[0])&np.isfinite(samples[1])
    got=[]
    for guess in samples:
        err=np.abs(x[ok]-guess[ok])*1e3
        got.append(dict(points=int(ok.sum()),median_mm=float(np.median(err)),
                        p90_mm=float(np.quantile(err,.9)),rms_mm=float(np.sqrt(np.mean(err**2)))))
    return got

if __name__=="__main__":
    _,p0,g0,m0=read_full(INPUT);_,p,g,m=read_full(CANDIDATE)
    plan=json.loads((HERE/"build.json").read_bytes())
    print("red XYZ",shape(plan,m0,m,g0,g))
    oldnew=[]
    for side,k in ((1.,0),(-1.,1)):
        print("bow coverage",side)
        oldnew.append([visible(m0,p0,g0,V13["openings"][k],side),visible(m,p,g,plan["openings"][k],side,plan["bow"][k]["liner"])])
    print(oldnew)

