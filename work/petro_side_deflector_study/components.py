from identify import *
from probe import vec

def candid(tris,lo,hi):
    return tris[np.all(tris.min(1)>=np.asarray(lo)-1e-7,axis=1)&np.all(tris.max(1)<=np.asarray(hi)+1e-7,axis=1)]

if __name__=='__main__':
    for sign in [1,-1]:
        m=M.copy()*[sign,1,1]
        t=candid(m,[3.942,12.920,8.9],[4.245,14.324,15.325])
        print('SIDE',sign,len(t))
        for k,g in enumerate(connected(t)):
            lo,hi=g.min((0,1)),g.max((0,1))
            print(k,len(g),lo.round(5),hi.round(5),Counter(g[:,:,1].round(4).ravel()))
            if len(g)<=18:
                print(np.unique(g.reshape(-1,3),axis=0).round(5).tolist())
        for rng in ([9.52,9.7],[14.93,15.32]):
            u=candid(m,[2.98,12.92,rng[0]],[4.29,14.325,rng[1]])
            print('END',rng)
            for g in connected(u):
                print(len(g),g.min((0,1)).round(5),g.max((0,1)).round(5))
                if len(g)>3:
                    for p in np.unique(g.reshape(-1,3).round(5),axis=0).tolist():print(p)
    f=candid(M,[3.927,12.925,9.4],[4.25,14.285,15.31])
    print('full star comps',[(len(g),g.min((0,1)).round(5).tolist(),g.max((0,1)).round(5).tolist()) for g in connected(f)])

