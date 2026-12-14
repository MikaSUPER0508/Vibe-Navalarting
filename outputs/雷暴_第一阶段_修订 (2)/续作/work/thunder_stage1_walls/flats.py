import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from meshops import normal,unit

def polygons(geom):
    for p in shapely.get_parts(geom):
        if p.geom_type=='Polygon' and not p.is_empty:
            yield p

def plane_patches(t,min_area):
    # Keep original elevations and plan-view angles. Only remove OBJ quantization
    # from faces that are already vertical or axis aligned.
    raw=normal(t); area=np.linalg.norm(raw,axis=1)/2
    normals=unit(raw)
    todo=area>1e-6
    for i in np.argsort(-area):
        if not todo[i]:
            continue
        n=normals[i].copy()
        axis=int(np.argmax(abs(n)))
        if abs(n[axis])>.99994:
            s=np.sign(n[axis]); n[:]=0; n[axis]=s
        elif abs(n[1])<.004:
            n[1]=0; n=unit(n)
        d=float(np.median(t[i]@n))
        dist=np.max(abs(t@n-d),axis=1)
        hit=todo & (normals@n>.99935) & (dist<.0055)
        if not hit[i]:
            n=normals[i]; d=float(t[i,0]@n)
            hit=todo & (normals@n>.99935) & (np.max(abs(t@n-d),axis=1)<.0055)
        todo[hit]=False
        if area[hit].sum()<min_area:
            continue
        axis=np.eye(3)[np.argmin(abs(n))]
        u=unit(np.cross(axis,n))
        w=np.cross(n,u)
        coords=np.stack([t[hit]@u,t[hit]@w],axis=-1)
        patch=unary_union([Polygon(x) for x in coords if Polygon(x).is_valid])
        patch=patch.buffer(.0018,join_style='mitre').buffer(-.0018,join_style='mitre')
        for p in polygons(patch.simplify(.007,preserve_topology=True)):
            if p.area>=min_area:
                yield n,d,u,w,p,int(hit.sum())

def convex_cells(poly):
    def corners(p):
        return len(p.exterior.coords)-1
    def quad(p):
        return p.geom_type=='Polygon' and not p.interiors and corners(p)<=4 and abs(p.convex_hull.area-p.area)<1e-8
    if quad(poly):
        return [poly]
    cells=list(polygons(shapely.constrained_delaunay_triangles(poly)))
    while True:
        merged=False
        for i,a in enumerate(cells):
            for j in range(i+1,len(cells)):
                b=cells[j]
                if a.boundary.intersection(b.boundary).length<1e-5:
                    continue
                joined=a.union(b).simplify(1e-7)
                if quad(joined):
                    cells[i]=joined
                    del cells[j]
                    merged=True
                    break
            if merged:
                break
        if not merged:
            break
    if abs(sum(p.area for p in cells)-poly.area)>1e-5:
        raise ValueError('Planar subdivision changed coverage')
    return cells

def panels(ship,t,group,key,wall,deck,thickness,threshold,small_hole=0.0):
    records=[]
    for n,d,u,w,poly,faces in plane_patches(t,threshold):
        if small_hole:
            holes=[h for h in poly.interiors if Polygon(h).area>small_hole]
            poly=Polygon(poly.exterior,holes)
        col=deck if n[1]>.84 else wall
        before=ship.next_id
        smallest=.00001
        for cell in convex_cells(poly):
            if cell.area<smallest:
                continue
            q=np.array(orient(cell,1).exterior.coords)[:-1]
            v=q[:,0:1]*u+q[:,1:2]*w+d*n
            if len(v)==4:
                v=v[[0,1,3,2]]
            ship.wedge(v,v-n*thickness,group,key,col)
        records.append({'group':group,'source':key,'normal':n.tolist(),'offset':d,'area':poly.area,
                         'source_faces_in_plane':faces,'first_id':before,'last_id':ship.next_id-1})
    return records


def prism(ship,poly,y0,y1,group,key,col):
    for cell in convex_cells(poly):
        if cell.area<1e-6:
            continue
        q=np.array(orient(cell,-1).exterior.coords)[:-1]
        v=np.c_[q[:,0],np.full(len(q),y1),q[:,1]]
        if len(v)==4:
            v=v[[0,1,3,2]]
        ship.wedge(v,v-[0,y1-y0,0],group,key,col)

def fixed_profile(ship,profiles,y0,y1,group,key,wall,topcoat=None,tol=.012):
    for p in polygons(unary_union(profiles).simplify(tol,preserve_topology=True)):
        if topcoat is None:
            prism(ship,p,y0,y1,group,key,wall)
        else:
            cap=min(.055,(y1-y0)/2)
            prism(ship,p,y0,y1-cap,group,key,wall)
            prism(ship,p,y1-cap,y1,group,key,topcoat)



def clip_above(t,level):
    result=[]
    for f in t:
        q=[]
        for a,b in zip(np.roll(f,1,axis=0),f):
            if (a[1]>level)!=(b[1]>level):
                q.append(a+(b-a)*((level-a[1])/(b[1]-a[1])))
            if b[1]>=level:
                q.append(b)
        for j in range(1,len(q)-1):
            result.append([q[0],q[j],q[j+1]])
    return np.array(result).reshape(-1,3,3)


