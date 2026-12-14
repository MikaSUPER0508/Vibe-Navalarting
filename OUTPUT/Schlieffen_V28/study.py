"""Read OBJ sections, deck levels and rail-card materials for the refit."""
from collections import Counter
import zipfile

import numpy as np
from shapely.geometry import box
from shapely import get_parts

from geometry import (HERE, OBJ, PROJECT, components, deck_polygons, document,
                      load_source, part_triangles, profile)

BOW = "gsb038_schlieffen_1944_bow_0"
FORWARD = "gsb038_schlieffen_1944_midfront_254"
AFT = "gsb038_schlieffen_1944_midback_59"
STERN = "gsb038_schlieffen_1944_stern_24"
FORWARD_ALLOY = "a1163b82-9034-4c95-98c2-b5a440c23456"
FORWARD_WOOD = "4d4c5355-cc20-4a9f-89e1-fb60e13f1219"
AFT_ALLOY = "48da5455-6125-4c8d-b45b-071d152ec5c0"
AFT_WOOD = "5a5d0b6a-3197-44c6-8f0b-712bcfb7337e"


def material_names():
    with zipfile.ZipFile(PROJECT/"施里芬.zip") as archive:
        name = next(n for n in archive.namelist() if n.endswith(".mtl"))
        lines = archive.read(name).decode("utf8", errors="replace").splitlines()
    mats = {}
    for line in lines:
        if line.startswith("newmtl "):
            key = line.split()[1]
            mats[key] = []
        elif line.startswith(("map_", "d ", "Tr ")):
            mats[key].append(line)
    return mats


def hull_surfaces(src):
    return np.concatenate([
        max((c for c in components(src[FORWARD, FORWARD_ALLOY]) if c[:,:,1].min() < -9.5),
            key=len),
        max(components(next(t for (o,m),t in src.items() if o == BOW)), key=len),
    ])


def bow_crease(triangles):
    """Edges shared by the X=9.7695 forecastle side and the flared bow."""
    from collections import defaultdict
    faces = defaultdict(list)
    for tri in triangles:
        on_wall = np.all(abs(tri[:,0]-9.7695)<.0001)
        for a,b in zip(tri,np.roll(tri,-1,axis=0)):
            if np.all(np.abs(np.array([a[0],b[0]])-9.7695)<.0001):
                key = tuple(sorted((tuple(a.round(6)),tuple(b.round(6)))))
                faces[key].append(on_wall)
    points = {pt for edge, incident in faces.items() if any(incident) and not all(incident)
              for pt in edge if 89.09<=pt[2]<=99.00 and 5.47<=pt[1]<=7.7}
    return np.array(sorted(points,key=lambda p:p[2]))


def outline(polygon, limit=.08):
    return [
        (round(p.area, 3), np.around(p.simplify(limit, preserve_topology=True).exterior.coords, 3).tolist())
        for p in sorted(get_parts(polygon), key=lambda p: p.area, reverse=True)
        if p.geom_type == "Polygon" and p.area>.15
    ]


def main():
    src = load_source(OBJ, {BOW, FORWARD, AFT, STERN})
    alloy = src[FORWARD, FORWARD_ALLOY]
    wood = src[FORWARD, FORWARD_WOOD]
    hull = hull_surfaces(src)
    print("Knuckle:",bow_crease(hull).tolist())
    n = np.cross(hull[:,1]-hull[:,0], hull[:,2]-hull[:,0])
    key = dict.fromkeys(k[1] for k in src)
    for mat, value in material_names().items():
        if mat in key:
            print("MTL",mat,value)
    print("SECTION X/Y sequence, positive X:")
    for z in (36.631,40.145,44,47.329,48,50,51,56,61,64.07,65,69.72,74,77.113,82.464,
              87.061,88.60,89.099,89.11,90.13,91.66,94.73,97.80,98.2,99.20,100.6,102,104.55,105.999,107.50):
        sec = profile(hull, 2, z)
        use = (sec[:,:,0].max(1)>6.0)&(sec[:,:,1].max(1)>3.0)&(sec[:,:,1].min(1)<8.0)
        print(z, sorted(set(tuple(p) for p in sec[use][:,:,:2].round(4).reshape((-1,2))
                            if p[0]>5.5 and 2.8<p[1]<8.05), key=lambda p:(p[1],p[0])))
    print("BOW SOURCE vertex candidates")
    points=np.unique(hull.reshape(-1,3).round(6), axis=0)
    for pp in points[(points[:,0]>5.0)&(points[:,1]>3.05)&(points[:,1]<7.80)&
                     (points[:,2]>36.58)&(points[:,2]<106.01)]:
        print(tuple(pp))
    print("PLATFORM traces (steel, wood) in x/z:")
    for ref, m1, m2, crop, ys in [
        (FORWARD,FORWARD_ALLOY,FORWARD_WOOD,box(-8,18,8,46.7),
         (10.3785,12.7785,15.1785,17.247,19.9785,20.7285,22.3785,23.406,24.7785,27.7785,29.1945)),
        (FORWARD,FORWARD_ALLOY,FORWARD_WOOD,box(-7,4,7,19.11),(18.3345,20.7285)),
        (AFT,AFT_ALLOY,AFT_WOOD,box(-7,-23,7,-3.00),(18.3345,20.7285,23.40)),
        (AFT,AFT_ALLOY,AFT_WOOD,box(-8,-35,8,-20),(10.3785,12.7785,14.181)),
    ]:
        for y in ys:
            print(ref[-9:],y,"metal",outline(deck_polygons(src[(ref,m1)],y).intersection(crop),.05))
            print(ref[-9:],y,"wood",outline(deck_polygons(src[(ref,m2)],y).intersection(crop),.05))

    # Measure the actual four components that contribute the barbette envelopes.
    for z,top,ref in ((78.68025,9.3465,BOW),(-86.31975,6.516,STERN),
                      (-45.32025,9.357,AFT),(57.68025,12.456,FORWARD)):
        t = next(t for (o,m),t in src.items() if o == ref)
        for c in components(t):
            lo,hi=c.min((0,1)),c.max((0,1))
            if -6.5<=lo[0]<-6.3 and 6.3<hi[0]<6.5 and abs((lo[2]+hi[2])*.5-z)<.02:
                p = np.unique(c.reshape((-1,3)).round(6),axis=0)
                print("Barbette reference",z,lo,hi,
                      Counter(zip(p[:,1].round(4),np.hypot(p[:,0],p[:,2]-z).round(3))).most_common(25))


if __name__ == "__main__":
    main()
