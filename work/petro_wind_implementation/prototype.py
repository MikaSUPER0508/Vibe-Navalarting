from pathlib import Path
from collections import Counter
import sys
import json

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'petro_wind_study'))
from fit_cap import *
from profile import support_groups
from probe import ET

# Levels and XZ control boundaries measured from the forward wind deflector.
LEVELS=[16.3845,16.4835,16.584,16.6845]
OUT_WIDE=np.array([[0,18.747],[1.6995,18.747],[3.393,16.3305]])
IN_WIDE=np.array([[0,18.7275],[1.689,18.7275],[3.372,16.323]])
OUT_TUCK=np.array([[0,18.696],[1.674,18.696],[3.342,16.314]])
IN_TUCK=np.array([[0,18.6765],[1.6635,18.6765],[3.321,16.308]])
LOW_WALL=np.array([[0,18.3465],[1.491,18.3465],[2.9925,16.203]])
SHOULDER=np.array([[0,18.447],[1.5435,18.447],[3.093,16.2345]])
WALL_INSIDE=np.array([[0,18.2475],[1.44,18.2475],[2.892,16.1715]])
APERTURE=15.354
UPPER_WALL=16.5045
SHELF_BOTTOM=15.333
FILE=HERE/'prototype.na'
COLOR={'deflector':'DB964C','floor':'8098A6','wall':'788C99','rib':'589AB8'}

def world(xz,y):
    return np.insert(xz,1,y,axis=1)

def panel(a,b,c,d): # all sections contain two XZ vertices
    return np.concatenate((a,b,c,d))

def enclosing_cell(v):
    v=np.array(v)
    if ng.volume(v,ng.F)<0:v=v[[1,0,3,2,5,4,7,6]]
    return v

def source_ribs():
    _,supports=support_groups()
    for sg in sorted(supports,key=lambda g:g[:,:,0].mean()):
        xyz=sg.reshape(-1,3)
        if xyz[:,0].mean()<=0 or xyz[:,2].mean()<16.33:continue
        lo,hi=xyz.min(0),xyz.max(0)
        m=(np.all(M[:,:,[0,2]].min(1)>=lo[[0,2]]-.012,axis=1)&
           np.all(M[:,:,[0,2]].max(1)<=hi[[0,2]]+.012,axis=1)&
           (M[:,:,1].min(1)>=15.3539)&(M[:,:,1].max(1)<=16.6636))
        source=next(t for t in connected(M[m]) if len(t)==14)
        pts=np.unique(source.reshape(-1,3),axis=0)
        low=pts[np.isclose(pts[:,1],APERTURE)]
        high=pts[np.isclose(pts[:,1],16.6635)]
        n=np.array([.81892,0,.57391]) if xyz[:,0].mean()>1.7 else np.array([0,0,1.])
        t=np.cross([0,1.,0],n)
        def split(a):return a[np.argsort(a@n)][:2],a[np.argsort(a@n)][2:]
        def ordered(a):return a[np.argsort(a@t)]
        inner,outer=split(low)
        outer_rows=[outer]
        for y in LEVELS[:3][1:]:
            outer_rows.append(pts[np.isclose(pts[:,1],y)])
        outer_rows.append(split(high)[1])
        heights=[APERTURE,LEVELS[0],LEVELS[1],LEVELS[2],16.6635]
        outer_rows=[outer_rows[0],outer_rows[0],*outer_rows[1:]]
        rows=[]
        for y,vertices in zip(heights,outer_rows):
            new_inner=ordered(inner.copy())
            # Millimetre-scale bite into the hidden source wall at the root.
            new_inner-=.003*n
            new_inner[:,1]=y
            new_outer=ordered(vertices.copy())
            new_outer[:,1]=y
            rows.append((new_inner,new_outer))
        yield source,rows

def generate():
    parts=[]
    trace=[]
    def append(role,v,tag):
        v=enclosing_cell(v)
        e=ng.convex_error(v,ng.F)
        assert e<.002,(role,tag,e)
        part=ng.make_vertex_hull(1+len(parts),v,color=COLOR[role],decimals=8,physics=False,armor=8)
        parts.append(part)
        trace.append((role,tag,v))
        return len(parts)
    outside=[OUT_WIDE,OUT_TUCK,OUT_TUCK,OUT_WIDE]
    inside=[IN_WIDE,IN_TUCK,IN_TUCK,IN_WIDE]
    pairs=[]
    strips=[]
    for i in range(2):
        boundary=slice(i,i+2)
        strips.append([])
        for k in range(3):
            lower=(world(inside[k][boundary],LEVELS[k]),world(outside[k][boundary],LEVELS[k]))
            upper=(world(inside[k+1][boundary],LEVELS[k+1]),world(outside[k+1][boundary],LEVELS[k+1]))
            strips[i].append(append('deflector',panel(*lower,*upper),[i,k]))
        shelves=append('floor',panel(world(LOW_WALL[boundary],SHELF_BOTTOM),world(OUT_WIDE[boundary],SHELF_BOTTOM),
                                    world(LOW_WALL[boundary],APERTURE),world(OUT_WIDE[boundary],APERTURE)),[i])
        wall=append('wall',panel(world(WALL_INSIDE[boundary],APERTURE),world(LOW_WALL[boundary],APERTURE),
                                 world(WALL_INSIDE[boundary],UPPER_WALL),world(LOW_WALL[boundary],UPPER_WALL)),[i,0])
        shoulder=append('wall',panel(world(WALL_INSIDE[boundary],UPPER_WALL),world(LOW_WALL[boundary],UPPER_WALL),
                                     world(WALL_INSIDE[boundary],LEVELS[-1]),world(SHOULDER[boundary],LEVELS[-1])),[i,1])
        pairs.append((shelves,wall,shoulder))
    ribsets=[]
    for k,(_,rows) in enumerate(source_ribs()):
        ribsets.append([append('rib',panel(*rows[j],*rows[j+1]),[k,j]) for j in range(4)])
    root=ET.Element('root')
    ship=ET.SubElement(root,'ship',author='NavalArt',description='Offline wind deflector corner study')
    ship.extend(parts)
    ET.SubElement(ship,'partGroups')
    ET.indent(root,space='  ')
    ET.ElementTree(root).write(FILE,encoding='utf-8',xml_declaration=True)
    return trace,strips,pairs,ribsets

def has_face(v,p):
    world={tuple(q.round(7)) for q in p}
    return sum(tuple(q.round(7)) in world for q in v)

def check(trace,strips,pairs,ribsets):
    _,_,by,_=read_parts(FILE)
    meshes={i:ng.mesh(e) for i,e in by.items()}
    assert len(by)==36 and len(ribsets)==6
    for i,(role,k,v) in enumerate(trace,1):
        x,f=meshes[i]
        assert np.max(abs(x-v))<2e-8
        assert ng.volume(x,f)>0
        assert len(np.unique(x.round(6),axis=0))==8
        assert np.min(np.linalg.norm(np.cross(x[f[:,1]]-x[f[:,0]],x[f[:,2]]-x[f[:,0]]),axis=1))>1e-7
        edges=Counter(tuple(sorted((a,b))) for tri in f for a,b in zip(tri,np.roll(tri,-1)))
        assert set(edges.values())=={2}
    sets=[*strips,*[p[1:] for p in pairs],*ribsets]
    vertical_pairs=[(a,b) for seq in sets for a,b in zip(seq,seq[1:])]
    corner_pairs=list(zip(strips[0],strips[1]))+list(zip(pairs[0],pairs[1]))
    worst=0.
    for a,b in vertical_pairs+corner_pairs:
        va,fa=meshes[a]
        vb,fb=meshes[b]
        nearest=np.linalg.norm(va[:,None,:]-vb[None,:,:],axis=2).min(1)
        closest=np.sort(nearest)[:4].max()
        assert closest<2e-8,(a,b,closest)
        worst=max(worst,closest)
        ia=np.argsort(nearest)[:4]
        ib=np.argmin(np.linalg.norm(va[ia,None,:]-vb[None,:,:],axis=2),axis=1)
        def diagonal(faces,ids):
            face=[tri for tri in faces if set(tri).issubset(ids)]
            assert len(face)==2
            return set(face[0])&set(face[1])
        da=diagonal(fa,set(ia))
        db=diagonal(fb,set(ib))
        if {int(ib[j]) for j in range(4) if ia[j] in da}!=db:
            p=va[ia]
            normal=np.cross(p[1]-p[0],p[2]-p[0])
            depth=abs((p[3]-p[0])@normal)/np.linalg.norm(normal)
            assert depth<.0015,(a,b,depth)

    # Sample the six closed sections against the exact source on all four levels.
    source,brackets=support_groups()
    source_points=np.unique(source.reshape(-1,3),axis=0)
    cap_probes=[]
    for seq in strips:
        for i in seq:
            v,f=meshes[i]
            v=v[(v[:,0]>1e-6)]
            cap_probes.extend(np.linalg.norm(v[:,None,:]-source_points[None,:,:],axis=2).min(1))
    assert max(cap_probes)<2e-8
    # A vertical ray through the open bay must pass from above the folds
    # down to the shelf, and encounter no roof, solid block or rib.
    sample=np.array([[.25,18.52],[.57,18.53],[.89,18.52],[1.31,18.54],[1.68,18.46],[2.50,17.19],[2.67,16.88]])
    tris=np.concatenate([v[f] for v,f in meshes.values()])
    open_count=0
    for x,z in sample:
        ray=ng.ray_hits([x,16.75,z],[0,-1,0],tris)
        if len(ray) and abs(16.75-min(ray)-APERTURE)<1e-7:open_count+=1
        else: print("blocked probe",x,z,(16.75-ray).round(5))
    assert open_count==len(sample),(open_count,sample)
    rib=ng.ray_hits([2.76,16.75,16.75],[0,-1,0],tris)
    assert len(rib) and abs(16.75-rib[0]-16.6635)<1e-7
    verified={'part_count':len(by),'deflector_solids':6,'rib_count':len(ribsets),'tested_shared_faces':len(vertical_pairs+corner_pairs),
              'max_shared_vertex_delta_m':worst,'source_vertex_checks':len(cap_probes),'max_source_vertex_delta_m':max(cap_probes),
              'clear_to_floor_probes':open_count,'all_closed':True,'prototype_hash':sha256(FILE.read_bytes()).hexdigest(),
              'v20_hash':sha256(BASE.read_bytes()).hexdigest()}
    (HERE/'proof.json').write_text(json.dumps(verified,indent=2),encoding='utf-8')
    print(json.dumps(verified,indent=2))

if __name__=='__main__':
    state=generate()
    check(*state)



