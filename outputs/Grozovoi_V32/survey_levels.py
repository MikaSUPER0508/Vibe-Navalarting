from survey_v32 import *
from build_v31 import meta
from build_v29 import A
from build_v25 import V as T25
from build_v26 import V as T26
for label in ('fore_tower','lookout'):
    ids=meta[label]
    print(label,len(ids),sum(i in part for i in ids))
    for i in [k for k in ids if k in part]:
        q=N.mesh(part[i])[0]
        print(i,q.min(0).round(4).tolist(),q.max(0).round(4).tolist(),part[i].find('color').get('hex'))
for key in ('midfront4','midfront11','midfront12','midfront15','midfront16','midfront29','midfront31','midfront159',
            'midfront2','midback4','midback8','midback100','midfront188','midfront189','midfront61','midfront62'):
    t=V.source(key)
    n=normal(t)
    u=n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
    keep=(abs(u[:,1])>.86)&(np.ptp(t[:,:,1],axis=1)<.012)
    y=np.round(t.mean(1)[:,1],3)
    cnts=[]
    for h in sorted(set(y[keep])):
        a=keep&(y==h)
        area=np.abs(n[a,1]).sum()*.5
        if area>.075:
            q=t[a].reshape(-1,3)
            cnts.append((float(h),int(sum(a)),round(float(area),3),q[:,[0,2]].min(0).round(4).tolist(),q[:,[0,2]].max(0).round(4).tolist()))
    print(key,'geometry',cnts,flush=True)
    if key in ('midfront4','midfront11','midfront15','midback4','midfront159','midfront61'):
        print('  face height extremes',t.min((0,1)).round(3),t.max((0,1)).round(3))

