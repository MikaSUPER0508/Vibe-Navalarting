from collections import defaultdict
import numpy as np

def normal(t):
    return np.cross(t[...,1,:]-t[...,0,:],t[...,2,:]-t[...,0,:])

def unit(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1e-15)

def compact(vertices,faces):
    p, remap=np.unique(vertices[faces].reshape(-1,3),axis=0,return_inverse=True)
    f=remap.reshape(-1,3)
    good=np.linalg.norm(normal(p[f]),axis=1)>1e-9
    return p,f[good],good

def edge_faces(f):
    out=defaultdict(list)
    for i,(a,b,c) in enumerate(f.tolist()):
        for j,k in ((a,b),(b,c),(c,a)):
            out[tuple(sorted((j,k)))].append(i)
    return out

def simplify(p,f,labels,locked,tolerance,min_faces=0,passes=12):
    # Endpoint QEM. Lock boundaries, crease junctions, and critical features.
    v=np.c_[p,np.ones(len(p))]
    n=unit(normal(p[f]))
    planes=np.c_[n,-np.einsum('ij,ij->i',n,p[f[:,0]])]
    q=np.zeros((len(p),4,4))
    for col in f.T:
        np.add.at(q,col,planes[:,:,None]*planes[:,None,:]/3)
    locked=locked.copy()
    for _ in range(passes):
        if len(f)<=min_faces: break
        edges=edge_faces(f)
        incident=defaultdict(list)
        neighbours=defaultdict(set)
        for i,row in enumerate(f):
            for j in row: incident[j].append(i)
        for (a,b),owners in edges.items():
            neighbours[a].add(b);neighbours[b].add(a)
            if len(owners)!=2 or labels[owners[0]]!=labels[owners[-1]]:
                locked[a]=locked[b]=True
        fn=unit(normal(p[f]))
        candidates=[]
        for (a,b),owners in edges.items():
            if len(owners)!=2 or (locked[a] and locked[b]): continue
            if len(neighbours[a]&neighbours[b])!=2: continue
            cost=np.einsum('ij,jk,ik->i',v[[b,a]],q[a]+q[b],v[[b,a]])
            for (aa,bb),cc in zip(((a,b),(b,a)),cost):
                if not locked[aa] and cc<=tolerance*tolerance:
                    candidates.append((max(cc,0.0)+1e-7*np.sum((p[a]-p[b])**2),aa,bb))
        used=set(); move=np.arange(len(p)); count=0
        for _,a,b in sorted(candidates):
            if a in used or b in used: continue
            ix=np.asarray(incident[a]); test=f[ix].copy()
            test[test==a]=b
            keep=(test[:,0]!=test[:,1])&(test[:,1]!=test[:,2])&(test[:,0]!=test[:,2])
            nn=normal(p[test[keep]])
            area=np.linalg.norm(nn,axis=1)
            if (area<1e-8).any() or (np.einsum('ij,ij->i',nn,fn[ix[keep]])<.70*area).any():
                continue
            used.add(a);used.add(b);used.update(neighbours[a]);used.update(neighbours[b])
            move[a]=b;q[b]+=q[a];count+=1
            if len(f)-2*count<=min_faces: break
        if not count: break
        f=move[f]
        good=(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])
        f=f[good];labels=labels[good]
    return f,labels

def pair_faces(p,f,labels):
    n=unit(normal(p[f]))
    candidates=[]
    for (a,b),owners in edge_faces(f).items():
        if len(owners)!=2: continue
        i,j=owners
        if labels[i]!=labels[j]: continue
        if n[i]@n[j]<.86: continue
        t=f[i].tolist()
        if t[(t.index(a)+1)%3]!=b: a,b=b,a
        t2=f[j].tolist()
        if t2[(t2.index(b)+1)%3]!=a: continue
        k=next(x for x in t if x not in (a,b))
        l=next(x for x in t2 if x not in (a,b))
        if k==l: continue
        ring=[k,a,l,b]
        s=p[ring];u=np.roll(s,-1,axis=0)-s
        quality=(np.cross(u,np.roll(u,-1,axis=0))@unit(n[i]+n[j]))/np.maximum(
            np.linalg.norm(u,axis=1)*np.linalg.norm(np.roll(u,-1,axis=0),axis=1),1e-15)
        if quality.min()<.008: continue
        score=1.7*(n[i]@n[j])+.65*quality.min()+.08*quality.mean()
        candidates.append((-score,i,j,[k,a,b,l]))
    used=set(); out=[]
    for _,i,j,quad in sorted(candidates):
        if i in used or j in used: continue
        used.update((i,j))
        out.append((quad,labels[i],(i,j)))
    for i,row in enumerate(f.tolist()):
        if i not in used: out.append((row,labels[i],(i,)))
    return out

def inward_offsets(p,f,depth):
    t=p[f]; n=unit(normal(t))
    # Angle-weighted vertex normals are stable under planar retriangulation.
    offsets=np.zeros_like(p)
    for j in range(3):
        x=unit(t[:,(j+1)%3]-t[:,j]);y=unit(t[:,(j+2)%3]-t[:,j])
        angle=np.arccos(np.clip(np.einsum('ij,ij->i',x,y),-1,1))
        np.add.at(offsets,f[:,j],n*angle[:,None])
    return -depth*unit(offsets)

 

def merge_straight_strips(p,units,error=.006):
    # Combine consecutive lip segments when their shared joint lies on the same run.
    polygons=[([v[0],v[1],v[3],v[2]],label,ix) if len(v)==4 else (v,label,ix)
              for v,label,ix in units]
    for _ in range(12):
        owners=defaultdict(list)
        for j,(v,label,ix) in enumerate(polygons):
            if len(v)!=4: continue
            for a,b in zip(v,v[1:]+v[:1]):
                owners[tuple(sorted((a,b)))].append(j)
        used=set(); updated=[]
        for edge,pair in owners.items():
            if len(pair)!=2 or any(k in used for k in pair): continue
            j,k=pair
            a,lab,ix=polygons[j];b,lab2,ix2=polygons[k]
            if lab!=lab2:continue
            edges={}
            for ring in (a,b):
                for s,t in zip(ring,ring[1:]+ring[:1]):
                    if tuple(sorted((s,t)))!=edge:edges[s]=t
            if len(edges)!=6:continue
            exterior=[next(iter(edges))]
            for _ in range(5):exterior.append(edges[exterior[-1]])
            if len(set(exterior))!=6 or edges[exterior[-1]]!=exterior[0]:continue
            pp=p[exterior];n=unit(normal(pp[:3]))
            if np.max(np.abs((pp-pp[0])@n))>error:continue
            keep=[]
            for i,q in enumerate(pp):
                left=pp[i-1];right=pp[(i+1)%6]
                axis=unit(right-left)
                d=q-left;t=d@axis
                if t<0 or t>np.linalg.norm(right-left) or np.linalg.norm(d-t*axis)>error:
                    keep.append(exterior[i])
            if len(keep)!=4:continue
            updated.append((keep,lab,ix+ix2));used.update(pair)
        if not used:break
        polygons=[x for j,x in enumerate(polygons) if j not in used]+updated
    return [([v[0],v[1],v[3],v[2]] if len(v)==4 else v,label,ix) for v,label,ix in polygons]




# Native 701 trilinear orientation, used to reject inward offsets that fold.
_CORNERS=np.array([[1,1,1],[0,1,1],[1,0,1],[0,0,1],[1,1,0],[0,1,0],[1,0,0],[0,0,0]])
_SAMPLES=np.array([[a,b,c] for a in (0.,.5,1.) for b in (0.,.5,1.) for c in (0.,.5,1.)])
_BASIS=np.where(_CORNERS[None,:,:],_SAMPLES[:,None,:],1-_SAMPLES[:,None,:])
_DERIVATIVES=np.stack([
    np.prod(_BASIS[:,:,[(j+1)%3,(j+2)%3]],axis=-1)*(2*_CORNERS[:,j]-1)
    for j in range(3)
],axis=-1)

def jacobian_min(ext,inner):
    if len(ext)==3:
        a,b,c=ext; i,j,k=inner
        ext=np.array([a,b,(a+c)/2,c])
        inner=np.array([i,j,(i+k)/2,k])
    v=np.concatenate([ext,inner])
    return float(np.linalg.det(np.einsum('sa,xsb->xab',v,_DERIVATIVES)).min())


