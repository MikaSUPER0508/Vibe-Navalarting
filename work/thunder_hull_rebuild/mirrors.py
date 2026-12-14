from rebuild_hull import *
from meshops import pair_faces
from collections import Counter
for forward,tol in [(False,.22),(True,.17)]:
    p,f,l=make_end(T,forward,tol)
    units=pair_faces(p,f,l)
    k=lambda t:tuple(sorted(tuple(row) for row in np.round(t,5)))
    allp={k(p[ids]):(ids,label,ix) for ids,label,ix in units}
    count=Counter()
    for ids,label,ix in units:
        v=p[ids]
        if v[:,0].min()>=0 and v[:,0].max()>.001 and k(v*[-1,1,1]) in allp:
            for y in [0.,2.65,2.9,3.15,3.46,4.4]:
                if y>=v[:,1].max():count[y]+=1
    print(forward,len(units),count)

