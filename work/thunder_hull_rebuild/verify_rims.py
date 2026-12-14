from rebuild_hull import *
from verify_hull import basic
from scipy.spatial import cKDTree
from meshops import unit,normal

def height(t,points):
    a,b,c=t[:,0],t[:,1],t[:,2]
    U=b[:,[0,2]]-a[:,[0,2]];W=c[:,[0,2]]-a[:,[0,2]]
    det=U[:,0]*W[:,1]-U[:,1]*W[:,0]
    values=[]
    for x,z in points:
        p=np.array([x,z])-a[:,[0,2]]
        d=np.where(abs(det)>1e-13,det,np.nan)
        s=(p[:,0]*W[:,1]-p[:,1]*W[:,0])/d
        y=(U[:,0]*p[:,1]-U[:,1]*p[:,0])/d
        good=(s>=-3e-6)&(y>=-3e-6)&(s+y<=1+3e-6)
        if good.any():
            values.append(np.max((a[:,1]+s*(b[:,1]-a[:,1])+y*(c[:,1]-a[:,1]))[good]))
        else:values.append(np.nan)
    return np.array(values)
ht,hc,hg,hv,ids,hi=basic(OUT/NAME)
Dtop=ht[(hg=='甲板')&(unit(normal(ht))[:,1]>.61)]
Rtop=ht[(hg=='甲板凸起')&(unit(normal(ht))[:,1]>.61)]
rr=Rtop[np.unique(Rtop.reshape(-1,3),axis=0,return_index=True)[1]//3]
p=np.unique(rr.reshape(-1,3),axis=0)
z=height(Dtop,p[:,[0,2]])
dz=p[:,1]-z
print('rim height relative deck', len(p),'missing',sum(~np.isfinite(z)),'range',np.nanpercentile(dz,[0,1,5,50,95,99,100]))
for q in np.where((abs(dz)>.20)|~np.isfinite(z))[0][:25]:
    print(p[q],dz[q])
mask=(hg=='水下外形')
s=ht[mask];print('sonar new',s.min((0,1)),s.max((0,1)))

