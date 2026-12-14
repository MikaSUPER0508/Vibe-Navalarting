from audit import *

def support_groups():
    c=M[(M[:,:,1].min(1)>=Y0-1e-5)&(M[:,:,1].max(1)<=Y1+1e-5)]
    groups=connected(c)
    return groups[0], [t for t in groups[1:] if len(t)==8 and abs(t[:,:,1].max()-16.6635)<1e-6]

def glom(L):
    keyed=[np.round(q,6) for q in L if np.linalg.norm(q[0]-q[1])>1e-5]
    combined=True
    while combined:
        combined=False
        for i,a in enumerate(keyed):
            if combined:break
            for j in range(i):
                b=keyed[j]
                for k in range(2):
                    for m in range(2):
                        if np.linalg.norm(a[k]-b[m])>1e-5:continue
                        da=a[1-k]-a[k];db=b[1-m]-b[m]
                        if da@db>=0 or abs(da[0]*db[1]-da[1]*db[0])/(np.linalg.norm(da)*np.linalg.norm(db))>5e-4:continue
                        keyed[j]=np.asarray([a[1-k],b[1-m]])
                        del keyed[i]
                        combined=True
                        break
                    if combined:break
                if combined:break
    return sorted([sorted(l.tolist()) for l in keyed])

if __name__=='__main__':
    strip,supports=support_groups()
    print('Support count',len(supports))
    for s in supports[:3]:print(np.unique(s.reshape(-1,3),axis=0))
    for axis,val,near in [(0,.431,(18.1,18.8)),(0,.366,(18.1,18.8)),(2,14.94,(2.94,3.5)),(2,14.59,(2.94,3.5)),(2,17.402,(2.2,2.8)),(2,7.852,(2.9,3.45)),(2,7.79,(2.88,4.1))]:
        u=2 if axis==0 else 0
        for name,mesh in [('strip',strip),('full',M)]:
            ss=section(mesh,axis,val).reshape(-1,2,3)
            mask=(ss[:,:,u].min(1)>=near[0])&(ss[:,:,u].max(1)<=near[1])&(ss[:,:,1].max(1)>15.2)&(ss[:,:,1].min(1)<16.72)
            print('SECTION',name,axis,val)
            for line in glom(ss[mask][:,:,[u,1]]):print(np.round(line,5).tolist())
    # Exterior supports below the upper cap, away from the chamfer and aft end.
    t=M[clip(M,[3.342,15.32,8.15],[3.52,16.39,15.70])]
    for s in connected(t):
        b=s.reshape(-1,3)
        lo,hi=b.min(0),b.max(0)
        print('LOWER',len(s),lo.round(4),hi.round(4),Counter(np.round(b[:,1],4)).most_common(12))
        small=s[(s[:,:,0].max(1)>3.394)&(s[:,:,0].min(1)>3.33)&(s[:,:,1].min(1)>15.1)&(s[:,:,1].max(1)<=16.385)]
        g=connected(small)
        for r in g:
            l,h=r.min((0,1)), r.max((0,1))
            if h[2]-l[2]<1:
                print('  external',len(r),l.round(4),h.round(4))


