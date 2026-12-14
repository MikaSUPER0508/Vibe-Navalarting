from live_diff import *
from collections import Counter
from survey_side import *

_,_,by,g=read_parts(D/'user_v21_uploaded.na')
for i,p in by.items():
    c=p.find('color')
    if c is None:continue
    h=c.get('hex')[:6]
    r,gg,b=map(lambda j:int(h[j:j+2],16),(0,2,4))
    if ((r>205 and gg>150 and b<110) or (r>220 and gg<55 and b<55) or (gg>215 and r<45 and b<45)):
        xyz=[float(p.find('position').get(k)) for k in 'xyz']
        if p.get('id') not in ('701','0'):continue
        v,f=ng.mesh(p)
        print(i,h,p.get('id'),[k for k,m in g.items() if i in m],v.min(0).round(5).tolist(),v.max(0).round(5).tolist(),
              np.unique(v[v[:,1]>v[:,1].max()-.005][:,[0,2]].round(5),axis=0).tolist())
print('\nupper sources')
mask=clip(M,[-2.9,21.8,3.5],[2.9,24.5,10.0])
outer=M[mask]
for y,n in sorted(Counter(outer[:,:,1].round(5).ravel()).most_common(35)):
    print('Y',y,n)
    q=outer[(np.isclose(outer[:,:,1],y,atol=5e-6,rtol=0)).sum(1)==2]
    for u in q:
        coords=u[np.isclose(u[:,1],y,atol=5e-6,rtol=0)][:,[0,2]]
        if coords[:,0].mean()>-.05 and coords[:,1].min()>3.6 and coords[:,1].mean()<8.5 and np.linalg.norm(coords[1]-coords[0])>.24:
            print(coords.round(5).tolist())
for z in (4.89,5.09,5.38,6.01,6.80,7.1,7.6,8.7):
    q=section(M,2,z).reshape(-1,2,3)
    m=(q[:,:,0].min(1)>0)&(q[:,:,0].max(1)<2.9)&(q[:,:,1].min(1)>21.4)&(q[:,:,1].max(1)<24.)
    print('section',z,glom(q[m][:,:,[0,1]]))

