import copy

import numpy as np
from shapely.geometry import Point, Polygon

from apertures import BOW_RECESS, projected_rim
from edit import order_cell
from edit import unit
from hawse import JOINT, Tube
from hawse_obj import BowSurvey, fair_x
from loft import perimeter, plate_inward
from stage import HAWSE,HULL,SHELL,V13,ng,rvec


# Existing 701 shell knots are whole indexes. Extra cuts concentrate near
# the relief and keep its width stations vertical through the visible area.
ROWS=np.array([0.,1.,1.5,2.,2.52,3.,3.43,4.,4.28,4.55,4.76,5.,5.40,6.])
COLUMNS=np.array([0.,1.,2.,2.275,2.55,3.,3.38,3.72,4.,4.55,5.,5.52,6.])
LEVEL_Z=np.array([0.,132.40,132.65,132.825,133.00,133.42,133.78,134.04,134.39,134.74,135.10,136.04,0.])
HOLE=(5,9,6,9)
LONG_MARGIN={(1,0),(1,1),(3,0),(3,1),(1,10),(1,11)}


def lerp_grid(reference,ys,zs):
    z0=np.arange(reference.shape[1])
    y0=np.arange(reference.shape[0])
    horiz=np.array([np.column_stack([np.interp(zs,z0,row[:,axis]) for axis in range(3)]) for row in reference])
    return np.stack([np.column_stack([np.interp(ys,y0,col[:,axis]) for axis in range(3)])
                     for col in horiz.transpose(1,0,2)],axis=1)


def metal_surface(ref,grid,opts):
    survey=BowSurvey()
    yz=grid[1:-1,1:-1,1:].reshape(-1,2)
    fair=fair_x(ref,yz)
    # Survey the real side shell and its depressed surface from the OBJ
    # along multiple parallel lines. Median removes grazing edge hits.
    d=np.array([[dy,dz] for dy in (-.15,-.075,0.,.075,.15)
                for dz in (-.15,-.075,0.,.075,.15)])
    sample=survey.values((yz[:,None,:]+d[None,:,:]).reshape(-1,2)).reshape(len(yz),-1)
    observed=np.array([np.median(row[np.isfinite(row)]) if np.isfinite(row).any() else x
                       for row,x in zip(sample,fair)])
    profile=BOW_RECESS.copy()
    profile[:,0]+=np.clip((profile[:,0]-6.0)/1.5,0.,1.)*.22
    form=Polygon(profile)
    dist=np.array([form.distance(Point(q)) for q in yz])
    influence=np.clip(1.-dist/.44,0.,1.)**2
    change=np.clip(observed-fair,-.83,.62)*influence
    shift=change.reshape(grid[1:-1,1:-1,0].shape)
    neighbors=np.pad(shift,((1,1),(1,1)),mode="constant")
    mean=(neighbors[2:,1:-1]+neighbors[:-2,1:-1]+neighbors[1:-1,2:]+neighbors[1:-1,:-2])*.25
    change=(.76*shift+.24*mean).ravel()
    # Blending across the old perimeter occurs on the same generators as
    # the adjacent hull with no moving outer vertices.
    grid[1:-1,1:-1,0]=(fair+opts*change).reshape(grid[1:-1,1:-1,0].shape)
    return observed


def build_bow(e, weight=.93):
    k0,k1,j0,j1=V13["bow"]["pocket"]
    ref=np.asarray(V13["bow"]["complete_rings"])[k0:k1+1,j0:j1+1]
    grid=lerp_grid(ref,ROWS,COLUMNS)
    shift=np.clip((grid[:,0,1]-grid[0,0,1])/.89,0.,1.)*np.clip((grid[-1,0,1]-grid[:,0,1])/.58,0.,1.)
    for i in range(1,len(ROWS)-1):
        z=grid[i,:,2]
        k=LEVEL_Z.copy()
        k[0],k[-1]=z[0],z[-1]
        k[1:-1]=np.clip(k[1:-1],z[0]+.057,z[-1]-.057)
        grid[i,:,2]=(1.-shift[i])*z+shift[i]*k
        assert np.min(np.diff(grid[i,:,2]))>.001
    metal_surface(ref,grid,weight)
    for i,j in LONG_MARGIN:
        ratio=(ROWS[i+1]-ROWS[i])/(ROWS[i+2]-ROWS[i])
        grid[i+1,j:j+2]=(1.-ratio)*grid[i,j:j+2]+ratio*grid[i+2,j:j+2]
    y0,y1,z0,z1=HOLE
    rect=perimeter(grid[y0:y1+1,z0:z1+1])
    assert Polygon(rect[:,1:]).is_valid
    old=V13["pockets"]
    results=[]
    opening=[]
    for item in (s for s in V13["openings"] if s["name"].startswith("艏")):
        op=copy.deepcopy(item)
        label=op["name"]
        prior=next(q for q in old if q["name"]==label)
        side=1. if label.endswith("右舷") else -1.
        mirror=np.array([side,1.,1.])
        e.remove(prior["plate_ids"],"按源改为横竖铺板")
        part=e.parts[op["exterior"]]
        # Work in the positive half first, reusing the right-hand stock
        # transform to keep the mirror agreement of the shell and the seat.
        right=next(s for s in V13["openings"] if s["name"]=="艏右舷")
        right_ring=e.parts[right["exterior"]]
        axes=ng.rotation(right_ring.find("rotation"))
        span=rvec(right_ring,"scale")
        ring=Tube(rvec(right_ring,"position"),axes,span[[0,2]]*.5,(-span[1]/2.,span[1]/2.))
        c=np.array(prior["source_center_m"])*mirror
        loc=-.052+(c-ring.center)@axes[:,1]
        seat_center=ring.center+axes[:,1]*loc
        local=np.linalg.solve(axes[[1,2]][:,[0,2]],(rect[:,1:]-seat_center[1:]).T).T/ring.radii
        raw=np.unwrap(np.arctan2(local[:,1],local[:,0]))
        direction=np.sign(raw[-1]-raw[0])
        close=raw[0]+direction*2*np.pi
        angles=[]
        for theta,next_theta in zip(raw,np.r_[raw[1:],close]):
            n=max(1,int(np.ceil(abs(theta-next_theta)/.50)))
            angles.extend(np.linspace(theta,next_theta,n,endpoint=False))
        def points(theta):
            a=np.c_[np.cos(theta),np.sin(theta)]
            seat=ring.points(a,JOINT,loc)
            trim=projected_rim(rect,(1,2),seat_center[1:],seat[:,1:]-seat_center[1:])
            return trim,seat
        trim,seat=points(angles)
        outline=Polygon(rect[:,1:])
        assert all(outline.buffer(1.e-6).contains(Point(pt)) for pt in seat[:,1:])
        ids=[]
        back=lambda q:plate_inward(q,side,.095)
        guide=[]
        for i in range(len(grid)-1):
            for j in range(grid.shape[1]-1):
                if y0<=i<y1 and z0<=j<z1:
                    continue
                if (i-1,j) in LONG_MARGIN:
                    continue
                end=i+2 if (i,j) in LONG_MARGIN else i+1
                pts=np.array([grid[i,j],grid[i,j+1],grid[end,j+1],grid[end,j]])*mirror
                ids.append(e.slab(HULL,pts,back(pts),SHELL,role=label+"横平竖直锚窝外板",armor=0))
                guide.append(pts.tolist())
        rim=[]
        clean_angles=[]
        def fit(a,b,depth=0):
            pts=np.array([a[0],a[1],b[1],b[0]])*mirror
            try:
                i=e.slab(HAWSE,pts,back(pts),SHELL,role=label+"短口缘过渡",armor=20)
            except ValueError:
                if depth==3:
                    raise
                mid=(a+b)*.5
                fit(a,mid,depth+1)
                fit(mid,b,depth+1)
            else:
                rim.append(i)
        for theta,next_theta in zip(angles,np.r_[angles[1:],close]):
            a,b=points([theta,next_theta])
            fit(a,b)
            clean_angles.append(theta)
        trim,seat=points(clean_angles)
        op["joints"][-2]=[op["exterior"],(seat*mirror).tolist()]
        opening.append(op)
        results.append(dict(name=label,ids=ids,rim=rim,grid=(grid*mirror).tolist(),quads=guide,
                         aperture=(rect*mirror).tolist(),seat=(seat*mirror).tolist(),old_plate_count=len(prior["plate_ids"])))
    e.plan["bow"]=results
    return opening

