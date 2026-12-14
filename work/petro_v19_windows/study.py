from probe import *
from collections import defaultdict

D = Path(__file__).resolve().parent
ref = np.load(D/'reference_bridge.npz')
T = ref['t']
names = ref['objects'][ref['labels'][:,0]]
M = T[names=='HP_MidBack_2']

def connected(tris, precision=5, edge=False):
    points = np.round(tris.reshape(-1,3),precision)
    _, inv = np.unique(points,axis=0,return_inverse=True)
    ids=inv.reshape(-1,3)
    groups = np.arange(len(ids))
    def root(i):
        while groups[i]!=i:
            groups[i] = groups[groups[i]]
            i=groups[i]
        return i
    seen={}
    for j,v in enumerate(ids):
        keys=[tuple(sorted((v[a],v[b]))) for a,b in [(0,1),(1,2),(2,0)]] if edge else v
        for k in keys:
            if k in seen:
                groups[root(j)] = root(seen[k])
            else:
                seen[k]=j
    out=defaultdict(list)
    for i in range(len(ids)):
        out[root(i)].append(i)
    return sorted((tris[g] for g in out.values()),key=len,reverse=True)

def section(tris,axis,value):
    segments = []
    for t in tris[(tris[:,:,axis].min(1)<value)&(tris[:,:,axis].max(1)>value)]:
        out=[]
        for a,b in zip(t,t[[1,2,0]]):
            if (a[axis]-value)*(b[axis]-value)<0:
                out.append(a+(b-a)*(value-a[axis])/(b[axis]-a[axis]))
        if len(out)==2:
            segments.append(out)
    return np.array(segments)

if __name__=='__main__':
    _,_,by,_=read_parts(NA)
    for i in [831,832,833,834,15623,15624,15625,15626]:
        print('PART',i,ET.tostring(by[i],encoding='unicode').split('</part>')[0])
    u=M[clip(M,[-3.6,14.30,10],[3.6,15.20,19])]
    print('M window region',len(u))
    o=u[(u[:,:,1].min(1)>14.35)&(u[:,:,1].max(1)<15.12)]
    for w in connected(o):
        lo,hi=w.min((0,1)),w.max((0,1))
        if hi[1]-lo[1]>.15:
            print('W',len(w),np.round(lo,5),np.round(hi,5),np.round((lo+hi)/2,5))
    candidates=M[clip(M,[-5,15.3,10],[5,18.3,20])]
    flat=np.max(candidates[:,:,1],axis=1)-np.min(candidates[:,:,1],axis=1)<.002
    print('WIND y layers',Counter(np.round(candidates[flat,:,1].mean(1),4)).most_common(50))
    for val in [16.823,17.402,18.123]:
        cut=section(candidates,2,val)
        print('SECT',val)
        for q in np.unique(np.round(np.sort(cut[:,:,0:2],axis=1),5).reshape(-1,4),axis=0):
            if q[2]>0 and q[3]>=15.2 and q[1]<17.25: print(q)
    print('WIND objects near front')
    for name,n in Counter(names[clip(T,[-4,15.6,15.8],[4,16.9,19.1])]).most_common(25): print(name,n)
