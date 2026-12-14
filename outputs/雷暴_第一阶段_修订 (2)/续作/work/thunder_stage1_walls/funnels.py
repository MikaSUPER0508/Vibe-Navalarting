from meshops import unit,normal
from flats import prism
from section_shapes import slice_poly
from shapely.geometry import MultiPoint,Point,LineString
import numpy as np

def outline(points):
    p=MultiPoint(points).convex_hull
    if p.geom_type!='Polygon':
        raise ValueError('Funnel contour has too few points')
    return p

def sample_ring(p,center,angles):
    result=[]
    for theta in angles:
        direction=np.array([np.cos(theta),np.sin(theta)])
        ray=LineString([center,center+15*direction])
        v=p.boundary.intersection(ray)
        if v.geom_type=='Point':
            point=v
        else:
            point=max(v.geoms,key=lambda z:z.distance(Point(center)))
        result.append([point.x,point.y])
    return np.array(result)

def band(ship,a,b,group,key,color):
    oldouter,oldinner=a
    newouter,newinner=b
    def edge(o,i,j,k):
        return np.array([o[k],o[j],i[k],i[j]])
    for j in range(len(oldouter)):
        k=(j+1)%len(oldouter)
        ship.wedge(edge(newouter,newinner,j,k),edge(oldouter,oldinner,j,k),
                    group,key,color)

def build_funnel(ship,t,group,key,steel,dark):
    v=np.unique(t.reshape(-1,3),axis=0)
    y0=float(v[:,1].min())
    zc=float((v[:,2].min()+v[:,2].max())/2)
    dz=v[:,2]-zc
    shallow=v[:,1]-.2985*dz
    steep=v[:,1]-.455*dz
    at_base=max(slice_poly(t,y0+.30),key=lambda p:p.area)
    rim0=np.asarray(at_base.exterior.coords).copy()
    rim0[:,1]+=.306*.30
    bottom=outline(rim0)
    shoulder=outline(v[(abs(shallow-10.2)<.016)&(v[:,1]>9.1)][:,[0,2]])
    flange=outline(v[(abs(shallow-10.533)<.035)&(v[:,1]>9.35)][:,[0,2]])
    rim=v[(abs(steep-11.5)<.025)&(v[:,1]>10.0)][:,[0,2]]
    throat_out=outline(rim)
    inside=[p for p in rim if throat_out.boundary.distance(Point(p))>.016]
    throat_in=outline(inside)
    angles=np.linspace(0,2*np.pi,16,endpoint=False)
    def ring(outer,inner,level,slope):
        center=np.array([(outer.bounds[0]+outer.bounds[2])/2,(outer.bounds[1]+outer.bounds[3])/2])
        def sample(p):
            q=sample_ring(p,center,angles)
            return np.c_[q[:,0],level+slope*(q[:,1]-zc),q[:,1]]
        return sample(outer),sample(inner)
    rings=[
        ring(bottom,bottom.buffer(-.17),y0,0.0),
        ring(shoulder,shoulder.buffer(-.20),10.2,.2985),
        ring(flange,flange.buffer(-.43),10.533,.2985),
        ring(throat_out,throat_in,11.503,.455),
    ]
    for a,b in zip(rings,rings[1:]):
        band(ship,a,b,group,key,steel)
    normals=unit(normal(t[:,::-1]))
    centerline=(normals[:,1]>.99)&(abs(t[:,:,1].mean(1)-8.49)<.009)
    floor=outline(t[centerline].reshape(-1,3)[:,[0,2]]).simplify(.045,preserve_topology=True)
    prism(ship,floor,8.43,8.49,group,key,dark)
    return {'method':'annular_lofts_by_OBJ_contours','source':key,'sides':len(angles),
            'base_y':y0,'floor_y':8.49,'top_slope':.455,
            'mouth_clear_area_xz_m2':throat_in.area,
            'first_id':ship.next_id-(3*len(angles)), 'last_id':ship.next_id-1}


