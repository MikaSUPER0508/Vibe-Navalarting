import numpy as np

from details import Surface

COMPONENTS=(37,38,39,42,54,55,56,57,58,59,61,63)


def unit(a):
    return a/np.linalg.norm(a)


def unity_angles(basis):
    return np.degrees([np.arcsin(np.clip(-basis[1,2],-1,1)),
                       np.arctan2(basis[0,2],basis[2,2]),
                       np.arctan2(basis[1,0],basis[1,1])])


def normal_to_skin(skin,y,z):
    samples=np.array([(a,b,skin.outward(z+b,y+a))
                      for a in (-.22,-.11,0,.11,.22)
                      for b in (-.58,-.29,0,.29,.58)])
    dy,dz,_=np.linalg.lstsq(np.c_[samples[:,:2],np.ones(len(samples))],
                           samples[:,2],rcond=None)[0]
    return unit(np.array([skin.sign,-dy,-dz]))


def skin_distance(skin,point,normal):
    lo,hi=-.75,.75
    for _ in range(24):
        t=(lo+hi)/2
        x,y,z=point+t*normal
        if x*skin.sign>skin.outward(z,y):
            hi=t
        else:
            lo=t
    return (lo+hi)/2


def fit(ship, source, hull, models, components=COMPONENTS):
    result={}
    for key in components:
        samples=source.components('Hull')[key].reshape(-1,3)
        cube=(samples.min(0)+samples.max(0))/2
        side=np.sign(cube[0])
        skin=Surface(hull,0,side)
        y,z=cube[1:]
        pivot=skin.xyz(z,y,skin.outward(z,y))
        normal=normal_to_skin(skin,y,z)
        direction=unit(np.cross([0,0,1],normal))
        tangent=unit(np.cross(direction,normal))
        basis=np.stack([direction,normal,tangent],axis=1)
        flat=(samples-pivot)@basis
        a,b=flat.min(0),flat.max(0)
        dx,dz=((b-a)*[1,0,1])[[0,2]]
        pos=pivot+direction*(a[0]+b[0])/2+tangent*(a[2]+b[2])/2
        kind=838 if key in (37,38) else 834
        prefab=models[f'{kind}_v']
        widths=np.ptp(prefab,axis=0)[[0,2]]
        scale=np.array([dx/widths[0],1,dz/widths[1]])
        # Remove duplicate mesh vertices before measuring seating.
        rim=np.unique((prefab[prefab[:,1]>.99]*scale).round(6),axis=0)
        distances=[skin_distance(skin,pos+p[0]*direction+p[2]*tangent,normal)
                   for p in rim]
        low=min(distances)-.029
        high=max(distances)+.018
        scale[1]=high-low
        iid=ship.stock('Stock hull frames',kind,pos+low*normal,unity_angles(basis),scale,
                       '212629',physical=False)
        result[str(key)]={'instance':iid,'part':kind,'dimensions_tangent_m':[dx,dz],
                          'expected_projection_m':[.018,float(high-min(distances))]}
    return result
