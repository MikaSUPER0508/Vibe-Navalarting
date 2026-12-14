from source import D,np,read_source
from collections import Counter

objs,_=read_source()
o=objs[2]
t=o.vertices[o.faces]
idx=np.sort(o.components()[0])
first=idx[((idx>=58)&(idx<=754))|((idx>=1337)&(idx<=1971))|(idx<23)]
shell=t[first]


def cut(triangles, axis, value):
    edges=np.array([[0,1],[1,2],[2,0]])
    front=triangles[:,edges[:,0],axis]
    aft=triangles[:,edges[:,1],axis]
    face,edge=np.where((front<value)!=(aft<value))
    a,b=triangles[face,edges[edge,0]],triangles[face,edges[edge,1]]
    t=(value-a[:,axis])/(b[:,axis]-a[:,axis])
    return (a+t[:,None]*(b-a)).reshape(-1,2,3)


if __name__=='__main__':
    under=shell[shell[:,:,1].max(1)<=1e-10]
    print('under triangles',len(under),'lower hull distinct levels')
    print(Counter(np.round(np.unique(under.reshape(-1,3),axis=0)[:,1],3)).most_common(35))
    for y in [-9.95,-9.5,-9,-8.5,-8,-7.85,-7.5,-7.0,-6.85,-6.75,-6.5,-6.1,-5,-3,-1,-.01,.001,1.,3.,5.,6.4,6.5]:
        q=cut(shell,1,y).reshape(-1,3)
        near=np.abs(q[:,0])<.35
        print('y',y, 'z', np.round([q[:,2].min(),q[:,2].max()],3),
              'center z', sorted(set(np.round(q[near,2],2))), 'points',len(q))
    for z in [-108,-106,-104,-100,-90,-80,-70,-40,-20,0,20,40,60,75,79,80,84,88,92,94,96,97,98,99,100,101,102,103,104,105,106,107,107.89]:
        q=cut(shell,2,z).reshape(-1,3)
        lo=q[q[:,1]<.000001]
        print('z',z,'Y', np.round([q[:,1].min(),q[:,1].max()],3),'under X',np.round(np.abs(lo[:,0]).max(),3) if len(lo) else None,'size',len(q))
