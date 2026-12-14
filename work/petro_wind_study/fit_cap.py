from profile import support_groups
from audit import *

PARAM=np.asarray([[-3.393,7.848],[-3.393,16.3305],[-1.6995,18.747],[1.6995,18.747],[3.393,16.3305],[3.393,7.848]])
PARAM_IN=np.asarray([[-3.372,7.848],[-3.372,16.323],[-1.689,18.7275],[1.689,18.7275],[3.372,16.323],[3.372,7.848]])
IDS=[16,15626,15625,15624,15623]

def horizontal_fit():
    _,_,by,groups=read_parts(BASE)
    lengths=[]
    for idx,i in enumerate(IDS):
        a,b=PARAM[idx:idx+2]
        center=(a+b)/2
        tangent=(b-a)/np.linalg.norm(b-a)
        normal=np.array([-tangent[1],tangent[0]])
        if normal@np.array([center[0],center[1]-14])<0:normal=-normal
        lengths.append(np.linalg.norm(b-a))
        vv,ff=ng.mesh(by[i])
        v=vv[vv[:,1]>16.3754][:,[0,2]]
        p=sorted(v,key=lambda p:p@normal)
        def line(pair):
            q=np.asarray(pair)-a
            return np.linalg.solve(np.c_[q@tangent,np.ones(2)],q@normal)
        inner_existing=line(p[:2]);outer_existing=line(p[2:])
        inner_source=line(PARAM_IN[idx:idx+2])
        print(i,'length',round(lengths[-1],5),'n',normal.round(5))
        for u in np.asarray([.02,.5,.98])*lengths[-1]:
            new_in=np.array([u,1])@inner_source
            old_in=np.array([u,1])@inner_existing
            old_out=np.array([u,1])@outer_existing
            overlap=min(0,old_out)-max(new_in,old_in)
            print('  (u, width, setback of cap from existing outer, supported width)',np.array([u,-new_in,old_out,overlap]).round(5))
    print('TOTAL',np.sum(lengths))
    strip,supports=support_groups()
    print('brackets',len(supports))
    for sign in [-1,1]:
        sg=[s for s in supports if sign*s[:,:,0].mean()>0]
        print(sign,len(sg))
        for s in sg:
            q=s.reshape(-1,3)
            selection=q[np.isclose(q[:,1],16.6635)]
            print(' rib',np.unique(selection[:,[0,2]],axis=0).round(5).tolist())
    tail=strip[(np.abs(strip[:,:,2]-7.848).min(axis=1)<.003)&(abs(strip[:,:,0]).min(1)>2.89)&(abs(strip[:,:,0]).max(1)<3.395)]
    for u in connected(tail):
        p=np.unique(u.reshape(-1,3),axis=0)
        print('aft end geom',len(u),p.round(4).tolist())

if __name__=='__main__':
    horizontal_fit()

