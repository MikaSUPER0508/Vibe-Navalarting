from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import sys

import numpy as np

D = Path(__file__).resolve().parent
ROOT = D.parents[1]
sys.path.insert(0, str(ROOT/'work'/'grozovoi_v12'))
import build_v12 as H
from meshops import compact, edge_faces, pair_faces, simplify
from validate_v8 import canonical, exterior

B, N, R, ET = H.B, H.N, H.R, H.ET
OBJ = Path('E:/海军素材/模型/雷暴 (2)/雷暴.obj')
BASE = D/'input_V17.na'
MODEL = D/'Grozovoi_V18.na'
SOURCE_HASH = '2111b0a57ac885978e69f46a1d4de53548112ac9c5686a0ac3dce9d1b7029c68'
BASE_HASH = 'a1d8f22cb2d00f11e8b3d39af38d2f042cbcd3d126eaa65c05029e82ecb3c4d4'
T = H.T.astype(float)
BOW_LOW, BOW_HIGH, BOW_Y = 55.47, 68.391, -4.824
STERN_Z = -55.5
BOW_SOURCE_LOW = 55.51
STERN_SOURCE_Z = -55.55
BOW_DUCTS = [np.arange(2414,2438),np.arange(2438,2462)]
STERN_DUCT = np.arange(113,137)
HULL, DECK = R.HULL, R.DECK
EPS = 2e-6

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def geom(part):
    return H.geom(part)

def points_key(p):
    return tuple(np.round(p,7))

def section_lines(triangles,axis,cut):
    lines,_ = B.cut(triangles,cut,axis)
    return np.asarray(lines)

def nearest_segment(points, lines):
    a = lines[:,0]
    d = lines[:,1]-a
    pos = np.clip(np.einsum('kij,ij->ki',points[:,None]-a,d)/
                  np.maximum((d*d).sum(1),1e-20),0,1)
    hits = a[None]+pos[:,:,None]*d[None]
    return np.linalg.norm(hits-points[:,None],axis=2).min(1)

def ray_end(lines, center, angles):
    d=np.column_stack((np.cos(angles),np.sin(angles)))
    a=lines[:,0]-center
    e=lines[:,1]-lines[:,0]
    q=d[:,0,None]*e[:,1]-d[:,1,None]*e[:,0]
    good=abs(q)>1e-12
    q=np.where(good,q,1.)
    t=(a[:,0]*e[:,1]-a[:,1]*e[:,0])/q
    f=(a[:,0]*d[:,1,None]-a[:,1]*d[:,0,None])/q
    hit=good & (t>=0.) & (f>=-2.e-6) & (f<=1.+2.e-6)
    return np.where(hit,t,-np.inf).max(1)

class Joint:
    def __init__(self,axis,cut,orientation,center,triangles,bounds=None):
        self.axis=axis
        self.cut=cut
        self.orientation=orientation
        self.coords=[i for i in range(3) if i!=axis]
        self.center=np.asarray(center) if center is not None else None
        line=section_lines(triangles,axis,cut+orientation*.000003)
        line[:,:,axis]=cut
        self.lines=line
        self.bounds=bounds
        self.gaps=[]
        self.roof=None
        self.bow_lip=False
        if center is None:
            xs=line.reshape(-1,3)
            knots=np.unique(np.round(xs[:,2],4))
            knots=knots[(knots>BOW_LOW+EPS)&(knots<BOW_HIGH-EPS)]
            self.knots=knots
        else:
            pts=np.unique(np.round(line[:,:,self.coords].reshape(-1,2),7),axis=0)
            a=pts-self.center
            angle=np.arctan2(a[:,1],a[:,0])
            r=ray_end(line[:,:,self.coords],self.center,angle)
            keep=(abs(np.linalg.norm(a,axis=1)-r)<.000035)
            angles=np.unique(np.round(angle[keep],5))
            angles=angles[np.r_[True,np.diff(angles)>.0002]]
            r=ray_end(line[:,:,self.coords],self.center,angles)
            a=np.column_stack((np.cos(angles),np.sin(angles)))*r[:,None]
            for _ in range(8):
                prev=np.roll(a,1,axis=0);after=np.roll(a,-1,axis=0)
                d=after-prev
                det=d[:,0]*(a[:,1]-prev[:,1])-d[:,1]*(a[:,0]-prev[:,0])
                dist=abs(det)/np.maximum(np.linalg.norm(d,axis=1),1e-12)
                keep=np.ones(len(angles),bool)
                for k in np.flatnonzero(dist<.00015):
                    if keep[k-1]:keep[k]=False
                if keep.all():break
                angles,a=angles[keep],a[keep]
            self.knots=angles
    def ranges(self,p,q):
        if self.center is None:
            delta=q[2]-p[2]
            if abs(delta)<1e-9:return []
            t=(self.knots-p[2])/delta
        else:
            a=p[self.coords]-self.center
            b=q[self.coords]-p[self.coords]
            d=np.column_stack((np.cos(self.knots),np.sin(self.knots)))
            nr=d[:,0]*a[1]-d[:,1]*a[0]
            dn=d[:,1]*b[0]-d[:,0]*b[1]
            t=np.divide(nr,dn,out=np.full_like(nr,-1.),where=abs(dn)>1e-12)
            t=np.where(((a+t[:,None]*b)*d).sum(1)>0.,t,-1.)
        edge_length=np.linalg.norm(q-p)
        guard=min(.49,.00025/max(edge_length,1e-8))
        return [p+(q-p)*f for f in sorted(t[(t>guard)&(t<1-guard)])]
    def project(self,p,deck=False):
        q=p.copy()
        if self.center is None:
            a=self.lines[:,0];b=self.lines[:,1]-a
            good=abs(b[:,2])>1e-12
            u=np.divide(q[2]-a[:,2],b[:,2],out=np.full(len(a),-10.),where=good)
            hit=(u>=-2e-5)&(u<=1+2e-5)
            if hit.any():
                sign=np.sign(q[0])
                x=(a[hit,0]+np.clip(u[hit],0,1)*b[hit,0])*sign
                q[0]=sign*x.max()
        else:
            v=q[self.coords]-self.center
            length=np.linalg.norm(v)
            angle=np.arctan2(v[1],v[0])
            r=ray_end(self.lines[:,:,self.coords],self.center,np.array([angle]))[0]
            if np.isfinite(r):q[self.coords]=self.center+v*(r/length)
        bow_crest=self.bow_lip and p[1]>5.155 and abs(p[0])>4.14
        if deck and self.roof is not None and not bow_crest:
            # The weather deck sits inboard of the bulwark. Project its edge
            # to the retained deck face, since a radial ray can hit the lip.
            limit=self.roof_extent
            x0=np.clip(q[0],-limit,limit)
            y=exterior(np.array([[x0,self.cut+self.orientation*.000004]]),self.roof,1.)[0]
            if np.isfinite(y):
                q[0]=x0
                q[1]=y
        if self.bow_lip and abs(p[0])>=4.18825 and p[1]>=5.09431:
            # Source lip is vertical; the retained inner face slopes into
            # the deck. The two sides must converge at the same true crest.
            sign=np.sign(p[0])
            if abs(p[0])>=4.20775:
                q[:2]=[sign*4.217184,p[1]-.003065]
            else:
                u=np.clip((p[1]-5.094344)/(5.193464-5.094344),0.,1.)
                q[:2]=[sign*(4.177184+.040*u),5.089899+.1005*u]
        self.gaps.append(float(nearest_segment(q[None],self.lines)[0]))
        return q

def triangulate(p):
    if len(p)==3:return [p]
    # Choose the diagonal or fan that maximizes the smallest triangle's relative area.
    def quality(tri):
        d=np.roll(tri,-1,axis=1)-tri
        return np.linalg.norm(B.normal(tri),axis=1)/np.maximum((d*d).sum((1,2)),1e-18)
    options=[]
    for j in range(len(p)):
        q=np.roll(p,-j,axis=0)
        tri=np.asarray([q[[0,k,k+1]] for k in range(1,len(q)-1)])
        options.append((quality(tri).min(),tri))
    score,tri=max(options,key=lambda x:x[0])
    if score<1e-6:
        # Collinear points on a shared seam still need to be retained.
        tri=np.array([[a,b,p.mean(0)] for a,b in zip(p,np.roll(p,-1,axis=0))])
    return [t for t in tri if np.linalg.norm(B.normal(t))>2e-8 and np.ptp(t,axis=0).max()>.00025]

def clip_faces(triangles,bounds,joints,source_shift=None):
    out=[]
    deck_keys=set()
    original_polygons=[]
    for tri in triangles:
        p=tri
        for axis,level,sign in bounds:
            p=B.clip(p,axis,level,sign)
            if len(p)<3:break
        if len(p)<3:continue
        if source_shift is not None:
            original,target,taper=source_shift
            p[:,2]+=(target-original)*np.maximum(0.,1.-abs(p[:,2]-original)/taper)
        q=[]
        for a,b in zip(p,np.roll(p,-1,axis=0)):
            if np.linalg.norm(a-b)<1e-7:continue
            q.append(a)
            for j in joints:
                if abs(a[j.axis]-j.cut)<EPS and abs(b[j.axis]-j.cut)<EPS:
                    q.extend(j.ranges(a,b))
        if len(q)<3:continue
        q=np.array(q)
        good=np.linalg.norm(q-np.roll(q,1,axis=0),axis=1)>1e-6
        q=q[good]
        if len(q)<3:continue
        original_polygons.append(q)
        n=H.unit(B.normal(tri))
        if n[1]>.94 and tri[:,1].mean()>3.35:
            deck_keys.update(points_key(a) for a in q)
    for q in original_polygons:
        for k,a in enumerate(q):
            for j in joints:
                if abs(a[j.axis]-j.cut)<EPS:
                    a=j.project(a,points_key(a) in deck_keys)
                    break
            q[k]=a
        for tri in triangulate(q):
            if any(np.max(abs(tri[:,j.axis]-j.cut))<1.5e-6 for j in joints):continue
            out.append(tri)
    return np.asarray(out)

def choose_material(tri,bow):
    n=H.unit(B.normal(tri))
    c=tri.mean(0)
    if n[1]>.70 and c[1]>(4.99 if bow else 3.40):
        return 'Deck'
    if bow and 3.65<c[1]<5.32 and 58.4<c[2]<63.4 and abs(c[0])<2.94:
        return 'Anchor Recesses'
    return 'Bow Hull' if bow else 'Stern Hull'

def plate(ship, outer, inside, group, reason, color=None):
    col=color or (DECK if group=='Deck' else HULL)
    return H.V10.emit_plate(ship,outer,inside,group,col,reason)


def simplify_polygon(p, indices, tolerance=.00030):
    active=list(indices)
    while len(active)>3:
        polygon=p[active]
        a=np.roll(polygon,1,axis=0)
        d=np.roll(polygon,-1,axis=0)-a
        u=np.einsum('ij,ij->i',polygon-a,d)/np.maximum(np.einsum('ij,ij->i',d,d),1e-18)
        distance=np.linalg.norm(polygon-a-d*u[:,None],axis=1)
        k=int(distance.argmin())
        if distance[k]>tolerance or not 0<=u[k]<=1:break
        del active[k]
    return active

def combine_planar(p, units):
    # Preserve original boundary nodes in the adjacency graph, and simplify only
    # the outside polygon of each complete panel when serializing it.
    active={j:(nodes if len(nodes)==3 else [nodes[k] for k in (0,1,3,2)],lab,ix)
            for j,(nodes,lab,ix) in enumerate(units)}
    for _ in range(140):
        edge_owners=defaultdict(list)
        for j,(ring,lab,indices) in active.items():
            for a,b in zip(ring,ring[1:]+ring[:1]):
                edge_owners[(a,b)].append(j)
        possible=set()
        for (a,b),js in edge_owners.items():
            for j in js:
                for k in edge_owners.get((b,a),[]):
                    if j!=k:possible.add((min(j,k),max(j,k)))
        candidates=[]
        for j,k in possible:
            a,lab,ia=active[j];b,col,ib=active[k]
            if col!=lab:continue
            ea=set(zip(a,a[1:]+a[:1]));eb=set(zip(b,b[1:]+b[:1]))
            shared=ea&{(e,d) for d,e in eb}
            outer=(ea-shared)|(eb-{(e,d) for d,e in shared})
            if len(outer)<3:continue
            mapping=dict(outer)
            if len(mapping)!=len(outer):continue
            ring=[min(mapping)]
            for _ in range(len(outer)-1):
                if ring[-1] not in mapping:break
                ring.append(mapping[ring[-1]])
            if len(set(ring))!=len(outer) or mapping.get(ring[-1])!=ring[0]:continue
            trimmed=simplify_polygon(p,ring)
            if len(trimmed)>4:continue
            q=p[trimmed]
            norm=H.unit(np.cross(q-q[0],np.roll(q,-1,axis=0)-q[0]).sum(0))
            if np.linalg.norm(norm)<.99 or np.max(abs((p[ring]-q[0])@norm))>.00085:continue
            vec=np.roll(q,-1,axis=0)-q
            if min(np.cross(vec,np.roll(vec,-1,axis=0))@norm)<1e-7:continue
            first=p[a];second=p[b]
            s1=np.cross(first-first[0],np.roll(first,-1,axis=0)-first[0]).sum(0)@norm
            s2=np.cross(second-second[0],np.roll(second,-1,axis=0)-second[0]).sum(0)@norm
            if min(s1,s2)<=1e-8:continue
            candidates.append((-(s1+s2),j,k,ring,lab,ia+ib))
        if not candidates:break
        used=set()
        for _,j,k,ring,lab,inds in sorted(candidates,key=lambda row:row[:3]):
            if j in used or k in used:continue
            active[j]=(ring,lab,inds)
            del active[k]
            used.update((j,k))
    out=[]
    for ring,lab,inds in active.values():
        q=simplify_polygon(p,ring)
        if len(q)==4:q=[q[0],q[1],q[3],q[2]]
        out.append((q,lab,inds))
    return out

def panels(ship,triangles,joints,bow):
    p,f,_=compact(triangles.reshape(-1,3).round(7),
                  np.arange(triangles.size//3).reshape(-1,3))
    _,unique=np.unique(np.sort(f,axis=1),axis=0,return_index=True)
    f=f[np.sort(unique)]
    labels=np.array([choose_material(t,bow) for t in p[f]])
    locked=np.zeros(len(p),bool)
    for j in joints:locked|=abs(p[:,j.axis]-j.cut)<EPS
    # Hold the opening perimeters and actual breaks in surface direction.
    normals=B.unit(B.normal(p[f]))
    for (a,b),owners in edge_faces(f).items():
        if len(owners)!=2 or labels[owners[0]]!=labels[owners[-1]] or normals[owners[0]]@normals[owners[-1]]<(.935 if bow else .86):
            locked[[a,b]]=True
    f,labels=simplify(p,f,labels,locked,.042 if bow else .048,0,14)
    quads=combine_planar(p,pair_faces(p,f,labels))
    ids=[]
    for nodes,group,contributors in quads:
        q=p[nodes]
        if len(q)==4:q=q[[0,1,3,2]]
        norm=H.unit(np.cross(q-q[0],np.roll(q,-1,axis=0)-q[0]).sum(0))
        # Keep the backing below the weather deck and away from the round bore.
        is_deck=group=='Deck'
        d=np.array([0.,-.024,0.]) if is_deck else -norm*.018
        rim_floor=np.interp(q[:,2].mean(),[55.47,58.50,60.95,63.18,68.39],[4.98,5.21,5.38,5.53,5.83]) if bow else 3.34
        if not is_deck and np.mean(q[:,1])>rim_floor:
            d*=.48
            d[1]=min(d[1],-.0025)
        def emit(ext,depth):
            inner=ext+depth
            for j in joints:
                at=abs(ext[:,j.axis]-j.cut)<EPS
                # Two point coordinates are enough to keep outer joins exact; keep backing inside the patch.
                for k in np.flatnonzero(at):
                    inner[k,j.axis]=ext[k,j.axis]
            return plate(ship,ext,inner,group,'OBJ hull or deck panel')
        try:
            ids.append(emit(q,d))
        except ValueError:
            for k in contributors:
                tri=p[f[k]]
                n=H.unit(B.normal(tri))
                try:ids.append(emit(tri,-n*.012))
                except ValueError:
                    if np.linalg.norm(B.normal(tri))>4e-7:
                        d2=-n*.006
                        if tri[:,1].mean()>rim_floor:d2[1]=min(d2[1],-.0015)
                        ids.append(plate(ship,tri,tri+d2,group,'OBJ closing panel'))
    return ids,len(f)

def loop_order(tri,axis):
    p,f,_=compact(tri.reshape(-1,3).round(7),np.arange(tri.size//3).reshape(-1,3))
    boundary=[edge for edge,owners in edge_faces(f).items() if len(owners)==1]
    adjacent=defaultdict(list)
    for a,b in boundary:adjacent[a].append(b);adjacent[b].append(a)
    if set(map(len,adjacent.values()))!={2}:raise ValueError(('Irregular OBJ duct',adjacent))
    used=set();loops=[]
    for a in sorted(adjacent):
        if a in used:continue
        seq=[a];prev=a;q=adjacent[a][0]
        while q!=a:
            seq.append(q)
            q,prev=next(k for k in adjacent[q] if k!=prev),q
        used.update(seq)
        loops.append(p[seq])
    if len(loops)!=2:raise ValueError(('OBJ duct does not have two mouths',len(loops)))
    return sorted(loops,key=lambda a:a[:,axis].mean())

def radius_at(lines,dirs):
    origin=np.zeros(2)
    angles=np.arctan2(dirs[:,1],dirs[:,0])
    return ray_end(lines,origin,angles)

def pipe(ship,key,triangles,group):
    low, high=loop_order(triangles,1)
    if key=='stern':
        # Existing stern duct is parallel to Y, with the lower mouth cut by the sloping transom.
        origin=np.array([0.,0.,-65.7585])
        axis=np.array([0.,1.,0.])
        radius=.221
    else:
        origin=low.mean(0)
        axis=H.unit(high.mean(0)-origin)
        radius=.221
    frame=H.make_frame(origin,axis)
    ll,hh=[H.local(x,frame) for x in (low,high)]
    end1=float(ll[:,2].max()+.043)
    end2=float(hh[:,2].min()-.043)
    pipe_id=H.native(ship,frame,radius,end2-end1,end2,group,'One full length 1148 hawse tube','63727A')
    v,f=geom(ship.parts[pipe_id]);uv=H.local(v,frame)
    ring=uv[(abs(uv[:,2]-end2)<.00002)&(abs(np.linalg.norm(uv[:,:2],axis=1)-.9*radius)<.000002)]
    native_angles=np.unique(np.round(np.arctan2(ring[:,1],ring[:,0]),7))
    native_dirs=np.c_[np.cos(native_angles),np.sin(native_angles)]
    if len(native_dirs)!=24:raise ValueError(('Unexpected stock pipe mesh',len(native_dirs)))
    result=[]
    for mouth,axial,end in ((ll,1,end1),(hh,-1,end2)):
        outer_edges=np.stack((mouth,np.roll(mouth,-1,axis=0)),1)
        angles=np.sort(np.r_[native_angles,np.arctan2(mouth[:,1],mouth[:,0])])
        angles=angles[np.r_[True,np.diff(angles)>2e-5]]
        if 2*np.pi+angles[0]-angles[-1]<2e-5: angles=angles[:-1]
        dirs=np.c_[np.cos(angles),np.sin(angles)]
        r=radius_at(outer_edges[:,:,:2],dirs)
        if not np.isfinite(r).all():raise ValueError(('Duct must contain its center',key))
        lip=dirs*r[:,None]
        a=outer_edges[:,0,:2];e=outer_edges[:,1,:2]-a
        rel=lip[:,None]-a
        q=(rel*e).sum(2)/(e*e).sum(1)
        dist=np.linalg.norm(rel-q[:,:,None]*e,axis=2)+np.maximum(0.,abs(q-.5)-.5)
        owners=dist.argmin(1)
        z=outer_edges[owners,0,2]+q[np.arange(len(q)),owners]*(outer_edges[owners,1,2]-outer_edges[owners,0,2])
        inner_poly=.9*radius*native_dirs
        t=radius_at(np.stack((inner_poly,np.roll(inner_poly,-1,axis=0)),1),dirs)
        a=np.c_[lip,z]
        b=np.c_[dirs*t[:,None],np.full(len(a),end)]
        ba=a+np.c_[dirs*.017,np.full(len(a),.008*axial)]
        bb=np.c_[dirs*(t+.026)[:,None],np.full(len(a),end)]
        ids=[]
        for j in range(len(a)):
            k=(j+1)%len(a)
            q=H.world(np.array([a[j],a[k],b[k],b[j]]),frame)
            w=H.world(np.array([ba[j],ba[k],bb[k],bb[j]]),frame)
            ids.append(plate(ship,q,w,group,'Collar bridging OBJ opening to circular bore','63727A'))
        result.append({'surface_rim':H.world(a,frame).tolist(),
                       'pipe_inner_rim':H.world(b,frame).tolist(),'parts':ids,'end':end})
    return {'id':pipe_id,'origin':origin.tolist(),'axis':axis.tolist(),
            'min_end':end1,'max_end':end2,'outer_radius':radius,'collars':result}

def selected(v,g,bow):
    a,b=v.min(0),v.max(0)
    if bow:
        return (g in {'Bow Hull','Deck','Anchor Recesses'} and a[2]>=BOW_LOW-2e-5
                and b[2]<=BOW_HIGH+2e-5 and b[2]>BOW_LOW+2e-5 and a[1]>=BOW_Y-2e-5)
    return (g in {'Stern Hull','Deck','Deck Edges'} and b[2]<=STERN_Z+2e-5 and a[2]<STERN_Z-2e-5)

def rework_shell(ship):
    gdict={i:g for g,ids in ship.groups.items() for i in ids}
    removals={}
    for i in list(ship.parts):
        g=gdict[i]
        if g not in {'Bow Hull','Deck','Anchor Recesses','Stern Hull','Deck Edges'}:continue
        v,_=geom(ship.parts[i])
        for mode in ('bow','stern'):
            if selected(v,g,mode=='bow'):
                removals[i]=mode
                ship.remove(i,'Replace shell and deck in '+mode+' work area')
                break
    retained=[]
    builder_groups=('Bow Hull','Deck','Stern Hull','Deck Edges')
    for g in builder_groups:
        for i in ship.groups[g]:
            v,f=geom(ship.parts[i])
            for cut in (BOW_LOW,BOW_HIGH,STERN_Z):
                if v[:,2].min()-.01<cut<v[:,2].max()+.01:
                    retained.extend(v[f])
                    break
            else:
                if g=='Bow Hull' and v[:,2].min()<BOW_HIGH and v[:,2].max()>BOW_LOW and abs(v[:,1].max()-BOW_Y)<.005:
                    retained.extend(v[f])
    retained=np.asarray(retained)
    bow_join=[Joint(2,BOW_LOW,-1,[0,1.55],retained)]
    aft_join=[Joint(2,STERN_Z,1,[0,1.62],retained)]
    bow_join[0].bow_lip=True
    for joint in bow_join+aft_join:
        roof=[]
        z=joint.cut+joint.orientation*.000004
        for i in ship.groups['Deck']:
            v,f=geom(ship.parts[i]);t=v[f]
            t=t[(t[:,:,2].min(1)<=z)&(t[:,:,2].max(1)>=z)]
            if len(t):roof.extend(t[H.B.unit(H.B.normal(t))[:,1]>.87])
        roof=np.array(roof)
        joint.roof=roof[:,:,[1,0,2]]
        r=section_lines(roof,2,z)
        joint.roof_extent=float(abs(r[:,:,0]).max()-.000005)
    cut_bow=[(2,BOW_SOURCE_LOW,1)]
    select_bow=T[:,:,2].max(1)>BOW_SOURCE_LOW
    select_bow[np.concatenate(BOW_DUCTS)]=False
    select_aft=T[:,:,2].min(1)<STERN_Z
    select_aft[STERN_DUCT]=False
    bow_t=clip_faces(T[select_bow],cut_bow,bow_join,(BOW_SOURCE_LOW,BOW_LOW,.27))
    aft_t=clip_faces(T[select_aft],[(2,STERN_SOURCE_Z,-1)],aft_join,
                    (STERN_SOURCE_Z,STERN_Z,.65))
    print('source faces',len(bow_t),len(aft_t),flush=True)
    b,bt=panels(ship,bow_t,bow_join,True)
    a,at=panels(ship,aft_t,aft_join,False)
    pipes={}
    for n,tri in enumerate(BOW_DUCTS):
        pipes[('starboard','port')[n]]=pipe(ship,'bow',T[tri],'Anchor Recesses')
    pipes['stern']=pipe(ship,'stern',T[STERN_DUCT],'Stern Hull')
    g=[max(j.gaps,default=0.) for j in bow_join+aft_join]
    print('join 3d gaps',np.round(g,8),flush=True)
    return {'removed':dict(Counter(removals.values())),'bow_panels':b,'stern_panels':a,
            'simplified_face_counts':[bt,at],'maximum_source_to_native_joint_errors_m':g,'ducts':pipes}

def screens(ship):
    group='Upper Screens'
    target=sorted(i for i in ship.groups[group] if 10169<=i<=10180)
    if len(target)!=12:raise ValueError(target)
    edge_group='Deck Edges'
    stations=np.array([14.8665,19.5015,22.2328,24.528,24.957])
    changed=[]
    measurements=[]
    for sign in (-1,1):
        rows=defaultdict(list)
        rails={}
        for i in ship.groups[edge_group]:
            v,_=geom(ship.parts[i]);lo,hi=v[:,2].min(),v[:,2].max()
            if not (13-EPS<=lo<27-EPS and hi<=27+EPS and min(v[:,0]*sign)>6.48 and max(v[:,1])<3.64):
                continue
            feet=[]
            for z in (lo,hi):
                end=np.flatnonzero(abs(v[:,2]-z)<1e-5)
                if len(end)!=4:continue
                outside=end[np.argsort(v[end,0]*sign)[-2:]]
                upper=int(outside[np.argmax(v[outside,1])])
                rows[round(float(z),4)].append(v[upper])
                feet.append(upper)
            if len(feet)==2:rails[i]=(v,feet)
        curve=np.array([max(lst,key=lambda p:p[0]*sign) for z,lst in sorted(rows.items())])
        crests=np.array([np.interp(stations,curve[:,2],curve[:,k]) for k in (0,1)]).T
        def crest(z):
            return np.array([np.interp(z,stations,crests[:,k]) for k in (0,1)])
        edge_parts=[]
        for i,(v,feet) in rails.items():
            w=v.copy();in_range=False
            for k in feet:
                z=v[k,2]
                if stations[0]-.001<=z<=stations[-1]+.001:
                    w[k,:2]=crest(z);in_range=True
            if in_range and np.max(np.linalg.norm(w-v,axis=1))>3e-7:
                ship.solid(w,edge_group,'Fit existing fascia crest to the common screen foot line',instance=i)
                changed.append(i)
            if in_range:edge_parts.append(i)
        wall_parts=[]
        for i in target:
            v,_=geom(ship.parts[i]);w=v.copy()
            if v[:,0].mean()*sign<0:continue
            base=np.flatnonzero((v[:,1]<3.67)&(v[:,0]*sign>6.48))
            if len(base)<2:continue
            endpoints=sorted({float(z) for z in v[base,2]})
            previous=-10
            for z in endpoints:
                if z-previous<.025:continue
                previous=z
                end=base[abs(v[base,2]-z)<.025]
                if len(end)==1 and len(base)==2:end=base
                if len(end)!=2:continue
                outer=end[np.argmax(v[end,0]*sign)]
                inner=end[1-int(end[1]==outer)]
                z=float(v[outer,2])
                x,y=crest(z)
                w[outer]=[x,y,z]
                w[inner]=[x-sign*.022,y,z]
                if len(base)==2:break
            ship.solid(w,group,'Seat the original flared screen on the common fascia crest',instance=i)
            changed.append(i)
            wall_parts.append(i)
        measurements.append({'side':sign,'wall_ids':wall_parts,'fascia_ids':edge_parts,
                             'crest':np.c_[crests,stations].tolist()})
    return {'adjusted':changed,'seating':measurements}

def seat_shanks(ship):
    result=[]
    for i in ship.groups['Bow Anchors']:
        part=ship.parts[i]
        if part.get('id')!='1194':
            continue
        scale=part.find('scale')
        pivot=part.find('position')
        # The stock shank extended into the weather deck. Set its hidden length while
        # keeping its lower end seated on the existing crown.
        delta=N.rotation(part.find('rotation'))[:,1]*(-.082)
        for a,d in zip('xyz',delta):
            pivot.set(a,format(float(pivot.get(a))+float(d),'.9g'))
        scale.set('y','0.18')
        ship.changed[i]='Shorten the shank below the weather deck; retain the existing crown and seating'
        result.append(i)
    return result

def verify(ship,report):
    _,parts,groups=H.read(MODEL)
    _,before,before_groups=H.read(BASE)
    assert len(parts)==len(ship.parts) and set(parts)==set(i for ids in groups.values() for i in ids)
    untouched=set(before)-set(ship.removed)-set(ship.changed)
    assert all(canonical(parts[i])==canonical(before[i]) for i in untouched)
    assert not any(p.get('id')=='1669' for p in parts.values())
    minimum=1e9
    for i,p in parts.items():
        if p.get('id')!='701':continue
        v,f=geom(p)
        delta=v[:4,2].mean()-v[4:,2].mean()
        facing=B.normal(v[f[:2]]).sum(0)[2]
        if min(delta,facing)<=0 or N.volume(v,f)<=1e-9 or B.jacobian_min(v[:4],v[4:])<-1e-8:raise ValueError(('701',i,delta,facing))
        minimum=min(minimum,delta)
    report.update({'parts_before':len(before),'parts_after':len(parts),'retained_parts':len(untouched),
                   'types':dict(Counter(p.get('id') for p in parts.values())),
                   '701_min_forward_m':float(minimum),'output_sha256':digest(MODEL),
                   'game_load_test':False,'removed':ship.removed,'changed':ship.changed,'added':ship.added})

def build():
    assert digest(BASE)==BASE_HASH and digest(OBJ)==SOURCE_HASH
    R.INPUT=BASE;R.MODEL=MODEL;R.OUT=D
    ship=R.Ship()
    result=rework_shell(ship)
    result['screen_joins']=screens(ship)
    result['shanks_seated']=seat_shanks(ship)
    ship.finish()
    root=ET.parse(MODEL)
    root.find('ship').set('description','Grozovoi V18 | OBJ bow and stern panels and through hawse tubes')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    result.update({'input_sha256':BASE_HASH,'obj_sha256':SOURCE_HASH,'obj_scale':15})
    verify(ship,result)
    (D/'Verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('parts',result['parts_before'],result['parts_after'],'screens',result['screen_joins']['adjusted'],flush=True)

if __name__=='__main__':
    build()

