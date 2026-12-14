from dataclasses import dataclass
import numpy as np

from study_v6 import HERE,INPUT,FORMER
from sections import source_arrays,cut,crossings
from anchor_probe import boundaries
from survey import bounds,ng


def clip(poly, axis, level, side, tol=1.e-8):
    out=[]
    for a,b in zip(poly, np.roll(poly,-1,axis=0)):
        da=(a[axis]-level)*side
        db=(b[axis]-level)*side
        if da>=-tol:
            out.append(a.copy())
        if ((da>tol and db < -tol) or (db>tol and da < -tol)):
            p=a+(b-a)*da/(da-db)
            p[axis]=level
            out.append(p)
    return np.array(out)


def polygons(triangles, planes):
    m=np.ones(len(triangles),bool)
    for axis,plane,side in planes:
        q=triangles[:,:,axis]*side
        m&=q.max(1)>=plane*side-1.e-7
    result=[]
    for t in triangles[m]:
        p=t
        for axis,level,side in planes:
            p=clip(p,axis,level,side)
            if len(p)<3:
                break
        if len(p)>=3:
            result.append(p)
    return result


def triangles(polys):
    for p in polys:
        for j in range(1,len(p)-1):
            t=np.array([p[0],p[j],p[j+1]])
            if np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0]))>2.e-7:
                yield t


def combine_pairs(t, tol=.001):
    """Combine only a convex pair with its actual shared edge and a coincident plane."""
    t=np.asarray(t, float)
    keys=np.rint(t*100000).astype(np.int64)
    adj={}
    for k,pk in enumerate(keys):
        for i,j in ((0,1),(1,2),(2,0)):
            e=tuple(sorted((tuple(pk[i]),tuple(pk[j]))))
            adj.setdefault(e,[]).append((k,i,j))
    used=set(); output=[]
    for e,items in adj.items():
        if len(items)!=2:
            continue
        (a,i,j),(b,k,l)=items
        if a in used or b in used:
            continue
        aa=t[a]; B=t[b][3-k-l];A=aa[3-i-j]
        n=np.cross(aa[1]-aa[0],aa[2]-aa[0]);n/=np.linalg.norm(n)
        if abs((B-A)@n)>tol:
            continue
        q=np.array([aa[i],A,aa[j],B]);v=np.roll(q,-1,axis=0)-q
        angles=np.cross(v,np.roll(v,-1,axis=0))@n
        if np.all(angles>1.e-8) or np.all(angles < -1.e-8):
            output.append(q);used.update((a,b))
    output.extend(p for i,p in enumerate(t) if i not in used)
    return output


def simplify_flat_fans(surface,tol=.003):
    from collections import Counter,defaultdict
    from shapely import Polygon,constrained_delaunay_triangles

    tri=np.asarray(surface)
    coords, idx = np.unique(np.round(tri.reshape(-1,3),7),axis=0,return_inverse=True)
    faces=[tuple(x) for x in idx.reshape(-1,3)]
    removed=0; worst=0.
    # Localize simplification to interior coplanar samples. Keep every source
    # sample on the perimeter, including the original mouth and the pipe relief.
    for _ in range(3):
        count=Counter();participation=defaultdict(list)
        for i,p in enumerate(faces):
            for j in range(3):
                count[tuple(sorted((p[j],p[(j+1)%3])))]+=1
                participation[p[j]].append(i)
        border={a for e,n in count.items() if n!=2 for a in e}
        used=set(); created=[]
        for idx,fl in participation.items():
            if idx in border or len(fl)<3 or used.intersection(fl):
                continue
            links=defaultdict(list)
            for i in fl:
                a,b=[j for j in faces[i] if j!=idx]
                links[a].append(b);links[b].append(a)
            if any(len(p)!=2 for p in links.values()):
                continue
            start=next(iter(links)); ring=[start]; last=start
            while True:
                step=next((n for n in links[last] if n not in ring),None)
                if step is None:
                    break
                ring.append(step);last=step
            if len(ring)!=len(links) or start not in links[last]:
                continue
            q=coords[ring];center=q.mean(0)
            _,_,basis=np.linalg.svd(q-center,full_matrices=False)
            planar=np.abs((np.r_[q,coords[idx][None]]-center)@basis[2]).max()
            if planar*2>tol:
                continue
            uv=(q-center)@basis[:2].T;poly=Polygon(uv)
            if not poly.is_valid or poly.area<1.e-7:
                continue
            fan=constrained_delaunay_triangles(poly)
            new=[]
            for g in fan.geoms:
                pts=np.asarray(g.exterior.coords)[:3]; j=np.linalg.norm(pts[:,None]-uv[None,:,:],axis=2).argmin(1)
                new.append(tuple(ring[k] for k in j))
            if len(new)!=len(fl)-2:
                continue
            used.update(fl);created.extend(new);removed+=1;worst=max(worst,float(planar*2))
        if not used:
            break
        faces=[t for i,t in enumerate(faces) if i not in used]+created
    return coords[np.array(faces)],removed,worst


def edge_loops(surface):
    from collections import Counter,defaultdict
    triangles=np.asarray(surface)
    points,labels=np.unique(np.round(triangles.reshape(-1,3),5),axis=0,return_inverse=True)
    conn=labels.reshape(-1,3)
    count=Counter(tuple(sorted((a,b))) for f in conn for a,b in zip(f,np.roll(f,1)) if a!=b)
    adj=defaultdict(list)
    for (a,b),c in count.items():
        if c==1:
            adj[a].append(b);adj[b].append(a)
    result=[]
    while adj:
        a=next(iter(adj)); frontier=[a]; ids=set()
        while frontier:
            x=frontier.pop()
            if x not in ids:
                ids.add(x);frontier.extend(y for y in adj[x] if y not in ids)
        if all(len(adj[i])==2 for i in ids):
            path=[a];previous=-1; x=a
            while True:
                nxt=next(n for n in adj[x] if n!=previous)
                if nxt==a:
                    break
                path.append(nxt);previous,x=x,nxt
            result.append(points[path])
        for i in ids:
            adj.pop(i)
    return result


def source():
    v,obj,core=source_arrays()
    bow,stern=core['bow_1_0'][0],core['stern_25_0'][0]
    front=next(v[f] for (k,_),f in obj.items() if k.endswith('bow_1_1'))
    rear=next(v[f] for (k,_),f in obj.items() if k.endswith('stern_25_1'))
    return bow,front,stern,rear,core['stern_25_0'][1]


if __name__=='__main__':
    bow,fdeck,stern,adeck,tube=source()
    cases=[('bow core',bow,[(2,128.45,1),(2,137.1,-1),(1,3.0775,1),(0,0,1)]),
           ('bow source pocket',bow,[(2,132.35,1),(2,135.66,-1),(1,4.28,1),(1,6.63,-1),(0,0,1)]),
           ('bow deck',fdeck,[(2,128.45,1),(2,137.1,-1),(0,0,1)]),
           ('stern core',stern,[(2,-129.5,-1),(1,1.54,1)]),
           ('stern tip',stern,[(2,-135.9,-1),(1,1.54,1)]),
           ('stern deck',adeck,[(2,-129.5,-1)])]
    for n,t,planes in cases:
        tt=np.array(list(triangles(polygons(t,planes))))
        print(n,len(tt),len(combine_pairs(tt)),bounds(tt.reshape(-1,3)))
        print('holes',[(len(q),bounds(q)) for q in boundaries(tt)])
