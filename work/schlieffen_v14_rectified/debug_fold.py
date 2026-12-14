from stage import *
from edit import order_cell,ORDERS
a=np.array([[3.26359,7.1965,134.74],[3.26655,7.2062,134.74],[2.74366,7.00962,134.53357],[2.71662,7.00481,134.53503]])
for offset in [[-.095,0,0],[-.095,.02,0],[-.095,.07,0],[.05,-.04,.03],[0,.05,-.05],[0,.025,.05],[0,.065,.03],[-.05,-.05,.05]]:
    b=a+offset
    pts=np.concatenate([a[[0,1,3,2]],b[[0,1,3,2]]])
    try:
        v=order_cell(pts)
        print(offset,True)
    except ValueError:
        print(offset,False)
    for j,tri in enumerate(([0,1,2],[2,3,0],[1,2,3],[3,0,1])):
        p=a[list(tri)]
        q=np.cross(p[1]-p[0],p[2]-p[0]); q/=np.linalg.norm(q)
        print(j,q.round(3))

