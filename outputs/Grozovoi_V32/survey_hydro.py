from survey_v32 import *
from hydro_v32 import stats,report
from collections import defaultdict
grp={i:k for k,v in groups.items() for i in v}
bins=defaultdict(lambda:[0,0.,0.,0.,0.])
records=[]
for i,p in part.items():
    y=float(p.find('position').get('y'))
    m,v=stats(p)
    if p.get('id') in ('0','701'):
        ve,fa=N.mesh(p)
        tv=abs(N.volume(ve,fa))
        hi=ve[:,1].max()
        lo=ve[:,1].min()
        rec=bins[(grp.get(i,'none'),'paint' if p.get('ignorePhysics') else 'body')]
        if y<=.125:
            rec[0]+=1;rec[1]+=v;rec[2]+=tv
            if v>1:records.append((v,tv,i,grp.get(i),y,lo,hi,ve.mean(0)[1],p.find('color').get('hex'),ve.min(0)[[0,2]],ve.max(0)[[0,2]]))
        rec[3]+=v;rec[4]+=tv
print('volumes')
for k,v in bins.items(): print(k,[round(float(q),4) for q in v])
for d in sorted(records,reverse=True)[:55]:print(d)

