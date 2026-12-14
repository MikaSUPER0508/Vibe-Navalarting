import numpy as np
import xml.etree.ElementTree as ET
from survey_side import *
from probe import sha256

Y=(13.983,14.0835,14.1825,14.283)
AFT=9.5505
ROW_OUT=[
    [[4.2435,AFT],[4.2435,15.303],[2.9925,15.303]],
    [[4.1925,AFT],[4.1925,15.252],[2.9925,15.252]],
]
ROW_IN=[
    [[4.2225,AFT],[4.2225,15.282],[2.9925,15.282]],
    [[4.1715,AFT],[4.1715,15.231],[2.9925,15.231]],
]
SOURCE=ROOT/'work/petro_v19_windows/inputs/reference.obj'
OUTPUT=D/'local_section_probe.na'
OUT=np.asarray([ROW_OUT[i] for i in (0,1,1,0)])
INSIDE=np.asarray([ROW_IN[i] for i in (0,1,1,0)])

def world(p,y):return np.insert(np.asarray(p),1,y,axis=1)

def make(i,points,color):
    if ng.volume(points,ng.F)<0:points=points[[1,0,3,2,5,4,7,6]]
    p=ng.make_vertex_hull(i,points,color=color,physics=False,decimals=8,armor=8)
    v,f=ng.mesh(p)
    assert ng.volume(v,f)>0
    assert ng.convex_error(v,f)<1e-7
    assert len(np.unique(v.round(6),axis=0))==8
    return p

def test():
    root=ET.Element('root')
    ship=ET.SubElement(root,'ship')
    for i in range(2):
        run=slice(i,i+2)
        for j in range(3):
            corners=np.concatenate((world(INSIDE[j][run],Y[j]),world(OUT[j][run],Y[j]),
                                    world(INSIDE[j+1][run],Y[j+1]),world(OUT[j+1][run],Y[j+1])))
            ship.append(make(1+i*3+j,corners,'D88944'))
    # One irregular section rib from the OBJ, with the tip at the inboard skin.
    # A 3 mm root key seats in the existing back wall.
    _,_,ribs,_=bank()
    match=[r for r in ribs if abs(r[:,:,2].min()-12.2685)<1e-6][0]
    z=np.unique(match[:,:,2])
    s=section(match,2,z.mean())
    print('rib silhouette lines',glom(s[:,:,:2]))
    # Each pair is (inner bound, outer bound) at the corresponding elevation.
    rows=[(3.990,3.993,13.683),(3.990,4.2225,13.983),(3.990,4.1865,14.0835),
          (3.990,4.1865,14.1825),(3.990,4.2225,14.2635)]
    for j,(lo,hi) in enumerate(zip(rows,rows[1:])):
        quad=lambda a:np.array([[a[0],a[2],z[0]],[a[0],a[2],z[1]],[a[1],a[2],z[0]],[a[1],a[2],z[1]]])
        ship.append(make(7+j,np.concatenate((quad(lo),quad(hi))),'599BB8'))
    ET.SubElement(ship,'partGroups')
    ET.ElementTree(root).write(OUTPUT,encoding='utf-8',xml_declaration=True)
    _,_,parts,_=read_parts(OUTPUT)
    meshes={i:ng.mesh(p) for i,p in parts.items()}
    assert len(meshes)==10
    source,turn,_,_=bank()
    pts=np.unique(np.concatenate([source,turn]).reshape(-1,3),axis=0)
    offset=0.
    for i in range(1,7):
        v,f=meshes[i]
        err=np.linalg.norm(v[:,None,:]-pts[None,:,:],axis=2).min(1)
        offset=max(offset,float(max(err)))
    assert offset<1e-7,offset
    pair_indexes=[(1,2),(2,3),(4,5),(5,6),(1,4),(2,5),(3,6),(7,8),(8,9),(9,10)]
    for a,b in pair_indexes:
        v=meshes[a][0];w=meshes[b][0]
        distance=np.linalg.norm(v[:,None,:]-w[None,:,:],axis=2)
        assert (distance.min(1)<1e-7).sum()==4
    for y,d in [(14.05,.16),(14.14,.16),(14.25,.15)]:
        hits=[]
        for i in range(1,11):
            v,f=meshes[i]
            if len(ng.ray_hits([4.31,y,z.mean()],[-1,0,0],v[f])):hits.append(i)
        assert len(hits)==2,hits
        for dz in (-.06,.06):
            u=z.mean()+dz
            assert sum(bool(len(ng.ray_hits([4.31,y,u],[-1,0,0],v[f]))) for v,f in meshes.values())==1
    assert sha256(V21.read_bytes()).hexdigest()=='72288ac088ebc3a27454a331ae777161dbc4163d0ed373b9c19bd0662b18a1d6'
    assert sha256(SOURCE.read_bytes()).hexdigest()=='162b5248144ec820f91d9a13e4e16bcb5672af7386f79810b975d4999064674c'
    print('10 closed parts, 10 shared faces, fold corners match original OBJ',offset)

if __name__=='__main__':
    test()

