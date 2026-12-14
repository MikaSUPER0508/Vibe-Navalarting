from basis17 import *
from study import T,OB,split_components
from scipy.spatial import cKDTree
rows=[]
for name in np.unique(OB):
    if not str(name).startswith('rsc043'):continue
    ii=np.flatnonzero(OB==name)
    parts=[ii[i] for i in split_components(T[ii],5)]
    a=np.array([T[i].min((0,1)) for i in parts]);b=np.array([T[i].max((0,1)) for i in parts]);dims=b-a
    for axis in (0,2):
        d=2-axis
        beams=np.flatnonzero((dims[:,axis]>1.25)&(dims[:,axis]<12)&(dims[:,axis]/np.maximum(dims[:,1],.001)>6)&(dims[:,1]>.035)&(dims[:,1]<.65)&(dims[:,d]<.65)&(dims[:,d]>.02)&(a[:,1]>2.5))
        for j in beams:
            cent=(a[j]+b[j])/2;length=dims[j,axis]
            pairs=[k for k in beams if k>j and abs(dims[k,axis]/length-1)<.1 and abs(a[k,axis]-a[j,axis])<.1 and abs(cent[d]-(a[k,d]+b[k,d])/2)<.12 and .06<abs(cent[1]-(a[k,1]+b[k,1])/2)<.85]
            for k in pairs:
                low=np.minimum(a[j],a[k]);high=np.maximum(b[j],b[k]);dep=dims[j,d]
                brace=np.flatnonzero((dims[:,axis]<.20*length)&(dims[:,axis]>.014)&(dims[:,d]>.09)&(dims[:,d]<1.30)&(dims[:,1]<1.35)&(b[:,1]>=low[1]-.12)&(a[:,1]<=high[1]+.08)&(a[:,axis]>=low[axis]-.03)&(b[:,axis]<=high[axis]+.03)&(a[:,d]<=high[d]+.035)&(b[:,d]>=low[d]-.035))
                if len(brace)<3 or len(brace)>22:continue
                idx=np.r_[j,k,brace];dim=b[idx].max(0)-a[idx].min(0)
                score=abs(len(brace)-4)+2*abs(np.log(length/dim[1]/8))+2*abs(np.log(dim[d]/dim[1]/1.2))
                rows.append((score,name,np.concatenate([parts[l] for l in idx]),axis,list(map(int,brace)),length,np.r_[low,high]))
rows.sort(key=lambda r:r[0])
render={};meta=[]
for rank,(score,name,idx,axis,br,length,loc) in enumerate(rows[:72]):
    pts=T[idx];v=pts.reshape(-1,3);v=v-(v.min(0)+v.max(0))/2
    render[str(rank)]=v[:,[axis,1,2-axis]].reshape(-1,3,3)
    meta.append(dict(name=str(name),faces=len(idx),dim=np.ptp(v[:,[axis,2-axis,1]],axis=0).round(3),ids=idx.tolist(),bounds=loc.round(3),score=score))
    if rank<15:print(rank,score,len(br),np.round(loc,3))
report_json('pair_options.json',meta)
np.savez_compressed(D/'pair_options.npz',**render)

