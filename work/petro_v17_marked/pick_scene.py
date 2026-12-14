from build17 import *
from verify16 import meshdb
_,ps=load(D/'candidate.na');m=meshdb(ps)
a=np.array([-7.,-2.,18.8]);b=np.array([0.,-6.4,17.95]);direction=(b-a)/np.linalg.norm(b-a)
right=np.cross(direction,[0,0,1]);right/=np.linalg.norm(right);up=np.cross(right,direction)
for xp,yp in [(810,241),(820,247),(835,250),(849,250),(875,254),(819,295),(840,310),(807,327),(800,412),(791,360),(846,350),(900,350),(700,390),(620,345)]:
 p=a+right*((xp/1080-.5)*6.8)+up*((.5-yp/870)*6.8*870/1080)
 r=p[[0,2,1]].copy();r[2]*=-1
 d=direction[[0,2,1]].copy();d[2]*=-1
 cand=[]
 for i,(v,f) in m.items():
    ctr=v.mean(0);bb=np.linalg.norm(v-ctr,axis=1).max()
    if np.linalg.norm(np.cross(ctr-r,d))>bb:continue
    t=v[f];q=t[:,0];l=t[:,1]-q;u=t[:,2]-q
    hh=np.cross(d,u);dd=(l*hh).sum(1);valid=abs(dd)>1e-9
    ds=np.divide(1,dd,where=valid,out=np.zeros_like(dd));k=r-q
    alpha=(k*hh).sum(1)*ds
    beta=np.cross(k,l)@d*ds
    time=(u*np.cross(k,l)).sum(1)*ds
    within=valid&(alpha>=0)&(beta>=0)&(alpha+beta<=1)&(time>0)
    if within.any():cand.append((float(time[within].min()),i))
 if cand:
    t,i=min(cand)
    print(xp,yp,i,b['changed'].get(str(i)) if False else note(i),np.round(r+t*d,4))

