from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent;sys.path.insert(0,str(D/'_deps'))
import numpy as np,trimesh,shapely
from shapely.geometry import Polygon
from shapely.ops import unary_union
d=np.load(D/'hull_source.npz');m=trimesh.Trimesh(d['v'],d['f'][:,::-1],process=False)
g=np.load(D/'grid.npz');Z,R=g['Z'],g['R']
def width(points):
    points=np.asarray(points);out=[]
    for x,y,z in points:
        i=int(np.clip(np.searchsorted(Z,z)-1,0,len(Z)-2));t=(z-Z[i])/(Z[i+1]-Z[i]);out.append(np.interp(y,R[i,:,1],R[i,:,0])*(1-t)+np.interp(y,R[i+1,:,1],R[i+1,:,0])*t)
    return np.array(out)
center=m.triangles_center;n=m.face_normals
diff=abs(abs(m.vertices[:,0])-width(m.vertices));dv=diff[m.faces]
region=(m.triangles[:,:,1].min(1)>.85)&(m.triangles[:,:,2].min(1)>-38)&(m.triangles[:,:,2].max(1)<31.1505)
outer=region&(abs(n[:,0])>.92)&(dv.max(1)<.04)
remove=region&(dv.max(1)<.14)
print('Region',int(region.sum()),'outer',int(outer.sum()),'remove',int(remove.sum()),'rest',int((~remove).sum()))
rows=[]
for side in [1,-1]:
    inds=np.where(outer&(center[:,0]*side>0))[0]
    pp=[Polygon(t[:,[2,1]]) for t in m.triangles[inds]];poly=unary_union([p for p in pp if p.area>1e-10])
    poly=poly.buffer(.00003).buffer(-.00003)
    polygons=list(poly.geoms) if poly.geom_type=='MultiPolygon' else [poly]
    print('SIDE',side,'polygons',len(polygons),'holes',sum(len(p.interiors) for p in polygons),'area',poly.area,'coords',sum(len(p.exterior.coords)+sum(len(h.coords) for h in p.interiors) for p in polygons))
    simple=poly.simplify(.005,preserve_topology=True);tr=shapely.constrained_delaunay_triangles(simple)
    print('triangles simplified',len(tr.geoms))
    (D/f'casing_domain_{side}.json').write_text(json.dumps(shapely.geometry.mapping(simple)),encoding='utf-8')
    rows.append(dict(side=side,polygons=len(polygons),holes=sum(len(p.interiors) for p in polygons),area=poly.area,triangles=len(tr.geoms)))
np.savez_compressed(D/'casing_masks.npz',outer=outer,remove=remove)
(D/'casing_study.json').write_text(json.dumps(rows,indent=2),'utf-8')
