from collections import defaultdict
import json

from build_v39 import D, native, np, points, xml_xyz

DEPTH=.18
GAP=.032


def rows_for(bounds, openings):
    a,c,y0,y1=bounds
    levels=sorted({y0,y1,*(q[2] for q in openings),*(q[3] for q in openings)})
    for low,high in zip(levels,levels[1:]):
        active=[q for q in openings if q[2]<(low+high)/2<q[3]]
        cuts=sorted({a,c,*(q[0] for q in active),*(q[1] for q in active)})
        for left,right in zip(cuts,cuts[1:]):
            sample=(left+right)/2
            yield left,right,low,high,[q[4] for q in active if q[0]<sample<q[1]]


def side_tiles(v, openings):
    aft,fore=v[4,2],v[0,2];bottom,top=v[2,1],v[0,1]
    assert np.allclose(v[[4,5,6,7],2],aft) and np.allclose(v[:4,2],fore)
    assert all(aft<q[0]<q[1]<fore and bottom<q[2]<q[3]<top for q in openings)
    for a,c,lo,hi,recesses in rows_for((aft,fore,bottom,top),openings):
        def at(s,z,y):
            f=(z-aft)/(fore-aft);g=(y-bottom)/(top-bottom)
            front=(1-g)*v[2+s]+g*v[s];rear=(1-g)*v[6+s]+g*v[4+s]
            p=(1-f)*rear+f*front
            p[0]-=(1 if s==0 else -1)*DEPTH*(s in recesses)
            return p
        yield np.array([at(s,z,y) for z in (c,a) for y in (hi,lo) for s in (0,1)])


def stern_tiles(v, openings):
    left,right=v[5,0],v[4,0];bottom,top=v[6,1],v[4,1]
    aft,fore=v[4,2],v[0,2]
    assert all(left<q[0]<q[1]<right and bottom<q[2]<q[3]<top for q in openings)
    for a,c,lo,hi,recesses in rows_for((left,right,bottom,top),openings):
        def at(x,y,z):
            f=(z-aft)/(fore-aft);g=(y-bottom)/(top-bottom)
            return np.array([x*(1+f*(v[0,0]/right-1)),y+f*(v[2,1]-bottom)*(1-g),z])
        yield np.array([at(x,y,z) for z in (fore,aft+DEPTH*bool(recesses)) for y in (hi,lo) for x in (c,a)])


def recess(b):
    prior=json.loads((D.parent/'alaska_v38'/'Verification.json').read_text('utf-8'))['louver_grilles']
    cut=defaultdict(list)
    for row in prior:
        i,h=row['id'],row['host'];p=b.old[i]
        assert p.get('id')=='54'
        vert=points(b.mesh[i]);lo,hi=vert.min(0),vert.max(0)
        axis=0 if h==1324 else 2
        frame=native.rotation(p.find('rotation'));n=-frame[:,1]
        assert n[2]<-.99 if h==1324 else abs(n[0])>.99
        side=0 if n[0]>0 else 1
        cut[h].append((lo[axis]-GAP,hi[axis]+GAP,lo[1]-GAP,hi[1]+GAP,side))
        # The slats retain their horizontal direction and keep their full height.
        travel=np.array([0.,0.,DEPTH]) if h==1324 else np.array([-np.sign(n[0])*DEPTH,0.,0.])
        b.transform(i,xml_xyz(p.find('position'))+travel,frame,xml_xyz(p.find('scale')),
                    'Set the original grille into a real wall recess, keeping its louvers outward')
        b.details['vents'].append(dict(id=i,host=h,front_direction=n.tolist(),shift=travel.tolist(),
                                        opening=cut[h][-1]))
    for i,holes in cut.items():
        v=native.mesh(b.old[i])[0]
        tiles=list(stern_tiles(v,holes) if i==1324 else side_tiles(v,holes))
        b.world_hull(i,tiles[0],'Cut actual shallow openings into the original vent wall')
        b.changed[i].find('vertexData').set('sym','None')
        keys=[i]+[b.add_wall_tile(i,q) for q in tiles[1:]]
        b.details['vent_wall_tiles'].append(dict(parent=i,ids=keys))
