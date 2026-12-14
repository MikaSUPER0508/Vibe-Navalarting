import xml.etree.ElementTree as ET

import numpy as np
from shapely import Polygon
from shapely.ops import unary_union

from refit import D, RED_DONE, STACKS_DONE, Revision, verts, ng, base, seam_distance, save_report
from survey import source_hull
from decks import cut, polygon_parts


def outline(source, center):
    ring = []
    for mesh in source.values():
        v = mesh.reshape(-1,3)
        points = v[(abs(v[:,1]-23.0385)<.00001)&(abs(v[:,2]-center)<5.7)&(v[:,0]>=0)&(v[:,0]<=3.001)]
        ring.extend(points.tolist())
    q = np.unique(np.round(ring,6),axis=0)
    assert len(q)==14
    return q[q[:,2].argsort()]


def build():
    src = source_hull()
    r = Revision(RED_DONE)
    sections = []
    for start, rim, center in [(43000,250001,12.30375),(43172,250043,-9.747)]:
        old = range(start,start+20)
        floor = min(verts(r.parts[i])[:,1].min() for i in old)
        q = outline(src,center)
        # Preserve a finite 0.5 mm lip on the outside of the sloped shoulder.
        cap_y = 23.038
        slices = []
        for x,_,z in q:
            # Make a finite end at either tip with a 0.15 mm wide chord.
            x = max(.000075,x)
            slices.append(np.array([[-x,floor,z],[x,floor,z],[-x,cap_y,z],[x,cap_y,z]]))
        body = []
        for j,(aft,bow) in enumerate(zip(slices,slices[1:])):
            i = start+j
            r.mesh(i,np.vstack((bow,aft)))
            body.append(i)
        r.removed.update(set(old)-set(body))
        # The straps use 2.5 m semicircles and 5 m straight prefab rails.
        z1,z2 = q[6:8,2]
        for first in range(start+20,start+32,4):
            for n,i in enumerate(range(first,first+4)):
                p = ET.fromstring(ET.tostring(r.parts[i]))
                position, scale = p.find('position'), p.find('scale')
                if n<2:
                    position.set('z', str([z2,z1][n]))
                    scale.attrib.update(x='1.276',z='1.276')
                else:
                    position.attrib.update(x=str([-3.,3.][n-2]),z=str(round((z1+z2)/2,7)))
                    scale.attrib.update(x=str(round((z2-z1)/5.,7)),z=str(round(.19/.17,7)))
                r.edits[i] = p
        collar = list(range(rim,rim+28,2))
        grille = list(range(43082,43091) if start==43000 else range(43248,43255))
        for i in collar:
            v = verts(r.parts[i])
            base_mask = np.isclose(v[:,1],23.0045)|np.isclose(v[:,1],23.3825)
            assert base_mask.sum()==4
            v[base_mask,1] = cap_y
            r.mesh(i,v)
        for i in [*(j+1 for j in collar),*grille]:
            v = verts(r.parts[i])
            v[v[:,1]<23.1,1] = cap_y
            r.mesh(i,v)
        sections.append((body,collar,q,floor,cap_y,grille))
    done = r.commit(STACKS_DONE)
    measures = []
    for body, rim, q, floor, cap_y, grille in sections:
        gap = max(seam_distance(verts(done[a])[:4],verts(done[b])[4:]) for a,b in zip(body,body[1:]))
        actual = np.vstack([verts(done[i]) for i in body])
        profile = Polygon(np.vstack((q[:,[0,2]],q[::-1,[0,2]]*[-1,1])))
        vertex_error = max(base.best_vertex_gap(q,actual))
        shoulders = np.vstack([verts(done[i]) for i in rim])
        rim_error = max(base.best_vertex_gap(shoulders[abs(shoulders[:,1]-23.0385)<.0001],actual))
        assert max(gap,vertex_error,rim_error)<.001
        volumes = [ng.volume(*ng.mesh(done[i])) for i in body]
        assert abs(sum(volumes)-profile.area*(cap_y-floor))<.001
        for y in [floor+.005,12.4,15.28,18.334,20.25,22.627,cap_y-.0001]:
            cross = unary_union([cut(verts(done[i])[ng.F],y) for i in body])
            assert cross.geom_type=='Polygon' and not cross.interiors
            assert profile.difference(cross.buffer(.001)).is_empty
        contacts = []
        for i in [*rim,*(j+1 for j in rim),*grille]:
            v = verts(done[i])
            foot = v[abs(v[:,1]-cap_y)<.00001]
            assert len(foot)==4
            assert profile.buffer(.001).covers(Polygon(foot[:,[0,2]]).convex_hull)
            contacts.extend(abs(foot[:,1]-cap_y))
            assert np.allclose(v[:,[0,2]],verts(r.parts[i])[:,[0,2]],atol=1e-6)
        assert base.ring_joint(done,rim)<.001
        assert base.ring_joint(done,[j+1 for j in rim])<.001
        for y in [23.039,23.12,23.25,23.38]:
            band = unary_union([cut(verts(done[i])[ng.F],y) for i in rim])
            assert len(list(polygon_parts(band.buffer(.00008))))==1,(y,band.geom_type)
            assert len(band.buffer(.00008).interiors)==1
        measures.append(dict(body=body,solid_volume_m3=sum(volumes),top_y=cap_y,base_y=floor,
                             max_snap_mm=1000*max(gap,vertex_error,rim_error),
                             collar_foot_max_gap_mm=1000*max(contacts)))
    save_report(r,STACKS_DONE,stacks=measures)


if __name__=='__main__':
    build()
