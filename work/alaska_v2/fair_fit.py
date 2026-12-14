from survey import np
from scipy.sparse import coo_matrix
from scipy.optimize import lsq_linear


def fit_region(grid, station_limits, last_row, strength, locked, limit):
    a,b=station_limits
    before=grid[:,:,0].copy()
    free=[(i,j) for i in range(max(1,a),b) for j in range(last_row) if not locked(i,j)]
    index={key:k for k,key in enumerate(free)}
    ii,jj,val=[],[],[]
    rhs=[]

    def equation(nodes, weights, target):
        row=len(rhs)
        for key,coeff in zip(nodes,weights):
            if key in index:
                ii.append(row)
                jj.append(index[key])
                val.append(coeff)
            else:
                target-=coeff*before[key]
        rhs.append(target)

    for key in free:
        equation([key],[1.],before[key])

    # Fit transverse and longitudinal sections jointly. Distance-weighted
    # secants account for the nonuniform spacing in the raked hull grid.
    for i in range(max(0,a-1),min(b+1,len(grid))):
        for j in range(last_row+1):
            for axis,(di,dj) in enumerate(((1,0),(0,1))):
                if i-di<0 or i+di>=len(grid) or j-dj<0:
                    continue
                keys=[(i-di,j-dj),(i,j),(i+di,j+dj)]
                if not any(k in index for k in keys):
                    continue
                p=np.array([grid[k][1:] for k in keys])
                left,right=np.linalg.norm(np.diff(p,axis=0),axis=1)
                t=left/(left+right)
                s=strength[axis]
                equation(keys,[-(1-t)*s,s,-t*s],0.)
    matrix=coo_matrix((val,(ii,jj)),shape=(len(rhs),len(free))).tocsr()
    old=np.array([before[key] for key in free])
    result=lsq_linear(matrix,np.array(rhs),bounds=(np.maximum(.0018,old-limit),old+limit),
                      lsmr_tol=1e-7,tol=1e-8)
    assert result.success
    for key,target in zip(free,result.x):
        base=before[key]
        # Fade into the accepted hull throughout the two bordering stations.
        i,j=key
        weight=min(1.,(i-a+1)/3.,(b-i)/3.,(last_row-j)/2.)
        grid[key][0]=base+weight*(target-base)


def fair_underwater(grid):
    result=grid.copy()
    fit_region(result,(1,27),14,(3.3,5.4),
               lambda i,j:(i<=8 and j<=8) or (i>23 and j<=1),1.70)
    fit_region(result,(45,63),13,(4.5,3.87),
               lambda i,j:j==0 or i==62 and j<3,.55)
    return result
