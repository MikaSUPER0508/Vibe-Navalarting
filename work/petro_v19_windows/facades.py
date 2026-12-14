from study import *

def nrm(a):
    return a / np.linalg.norm(a)

def vertices_on_source():
    u = M[clip(M,[-3.6,14.3,10],[3.6,15.2,19])]
    where = (u[:,:,1].min(1)>14.35)&(u[:,:,1].max(1)<15.12)
    groups=connected(u[where])
    oblique = next(g for g in groups if len(g)==72 and g[:,:,0].min()>1.52 and g[:,:,0].min()<1.54)
    straight = next(g for g in groups if len(g)==44 and g[:,:,0].min()>2.85)
    return oblique, straight

def obj_centers():
    oblique, straight=vertices_on_source()
    tangent=nrm(np.array([1.5,0,-2.142]))
    q=np.unique(oblique.reshape(-1,3),axis=0)
    band=q[np.isclose(q[:,1],14.643)]
    order=band[np.argsort(band@tangent)]
    diagonals=order.reshape(3,4,3).mean(axis=1)
    q=np.unique(straight.reshape(-1,3),axis=0)
    band=q[np.isclose(q[:,1],14.643)]
    order=band[np.argsort(-band[:,2])]
    sides=order.reshape(2,4,3).mean(axis=1)
    return diagonals, sides, tangent

def cast_axis(tris, axis, val, points):
    answers=[]
    for p in points:
        a=p.copy()
        a[axis]=val
        b=np.zeros(3)
        b[axis]=1 if val<0 else -1
        h=ng.ray_hits(a,b,tris)
        answers.append(val+b[axis]*min(h) if len(h) else np.nan)
    return answers

if __name__=='__main__':
    diag,sides,tangent = obj_centers()
    print('OBJ window source xz centers',diag, sides)
    # Summarize original shell facets by triangle normals and dominant picture-scale area.
    u=M[clip(M,[0,14.5,12.8],[3.3,15,18.7])]
    u=u[(u[:,:,1].min(1)<14.6)&(u[:,:,1].max(1)>14.95)]
    cross=np.cross(u[:,1]-u[:,0],u[:,2]-u[:,0])
    area=np.linalg.norm(cross,axis=1)
    for k in np.argsort(-area)[:23]:
        if area[k]<.035:break
        print('OBJ wall',u[k].round(5).tolist(),(cross[k]/area[k]).round(4).tolist(),round(area[k]/2,5))
    for x in [.431,1.12,1.46]:
        p=np.array([[x,y,0.] for y in np.arange(16.385,16.685,.025)])
        z=cast_axis(M,2,23.,p)
        print('OBJ WIND FRONT',x,np.c_[p[:,1],z].round(5).tolist())
    for i in [15623,15624,15625,15626,17541,17542]:
        p=read_parts(NA)[2][i]
        v,f=ng.mesh(p)
        print('NA',i,v.round(6).tolist())
