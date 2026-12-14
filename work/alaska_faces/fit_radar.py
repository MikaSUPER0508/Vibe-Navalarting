from pathlib import Path
import sys

D=Path(__file__).resolve().parent
V3=D.parent/"alaska_v3"
sys.path.insert(0,str(V3))
from survey import native,np
from layout import normals,unit
from build import Field
from scipy.spatial.transform import Rotation


def basis(n):
    u=unit(np.array([0.,1.,0.])-n*n[1])
    return np.column_stack((np.cross(u,n),u,n))


def thin_radar(part,volumes,stock,side):
    f=native.F[6:8] if side>0 else native.F[4:6]
    hull=native.mesh(part)[0][f]
    n=unit(normals(hull).mean(0))
    rot=basis(n)
    angles=Rotation.from_matrix(rot).as_euler("YXZ",degrees=True)[[1,0,2]]
    w,parameter=np.unique(stock.reshape(-1,3),axis=0,return_inverse=True)
    field=Field(np.concatenate(volumes))
    # Choose a scale that keeps all of the hidden backplate within the
    # forward sloped wall and leaves the flat array face exposed.
    sq=w[:,2]<.025
    fit=None
    for scale in (.76,.73,.70,.67,.64):
        q=w @ rot.T * scale
        for y in (18.45,18.55,18.65,18.75):
            for z in (20.15,20.25,20.35,20.45):
                x=(n@hull[0,0]-n[1]*y-n[2]*z)/n[0]
                anchor=np.array([x,y,z])
                for depth in (.021,.033,.052):
                    p=anchor-n*depth
                    seats=q+p
                    d=abs(seats[:,0])-field.width(seats[:,1],seats[:,2])
                    baseline=float(d[sq].max())
                    face=(w[:,2]>.180)
                    visible=float(np.mean(d[face]>.02))
                    cost=6*max(0,baseline+.001)+.9*(1-visible)+.75*(.76-scale)+.15*abs(z-20.32)+.06*abs(y-18.55)
                    if fit is None or cost<fit[0]:
                        fit=(cost,scale,p,baseline,visible)
    _,scale,p,protrusion,visible=fit
    return dict(scale=scale,angles=angles.tolist(),position=p.tolist(),seating_ref=p.tolist(),
                bearing_normal=n.tolist(),local_plate_center=[0.,0.,0.],
                stock_normal=[0.,0.,1.],back_plate_max_projection_m=protrusion,
                array_face_visible_fraction=visible)
