from itertools import permutations,product
import numpy as np
import native_geometry as N
from meshops import jacobian_min,normal,unit

GRID=np.array(list(product([1,0],repeat=3)))[:,[2,1,0]]
LOOKUP={tuple(p):i for i,p in enumerate(GRID)}
FACE_SET={tuple(sorted(t)) for t in N.F.tolist()}

def choices():
    result=[]
    for axes in permutations(range(3)):
        for flips in product([0,1],repeat=3):
            p=np.array([LOOKUP[tuple(q[list(axes)]^flips)] for q in GRID])
            if N.volume(GRID[p],N.F)<0:
                continue
            matched=all(tuple(sorted(q)) in FACE_SET for q in p[N.F])
            result.append((not matched,p))
    return sorted(result,key=lambda a:a[0])

CHOICES=choices()
EXACT=np.array([p for changed,p in CHOICES if not changed])
PROJECTED_Z=N.F[:2]
def orient(v):
    cand=v[EXACT]
    delta=cand[:,:4,2].mean(1)-cand[:,4:,2].mean(1)
    vectors=normal(cand[:,PROJECTED_Z])
    outward=vectors.sum(1)
    forward=unit(outward)[:,2]
    eligible=(delta>1e-8)&(forward>1e-8)
    if np.any(eligible):
        score=np.where(eligible,forward+.002*delta/(max(delta)+1e-12),-np.inf)
        return cand[np.argmax(score)]
    for _,p in CHOICES:
        test=v[p]
        if test[:4,2].mean()>test[4:,2].mean()+1e-8 and normal(test[N.F[:2]]).sum(0)[2]>1e-8:
            # This affects only flat faces, to within the project's 1 mm tolerance.
            faces=N.F.reshape(-1,2,3)
            warp=[]
            for a,b in faces:
                q=test[np.unique(np.r_[a,b])]
                warp.append(abs(np.dot(q[-1]-q[0],unit(normal(q[:3])))))
            if max(warp)<.0002:return test
    raise ValueError(('Cannot orient without altering geometry',v.tolist()))

