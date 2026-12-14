from collections import defaultdict
import copy
import json
import math
import xml.etree.ElementTree as ET

import numpy as np

from study_v6 import HERE,V5,INPUT,FORMER,load,tagged
from survey import PROJECT,ng,sha
from mesh_patch import source,polygons,triangles,simplify_flat_fans,edge_loops
from sections import cut,crossings
from anchor_probe import boundaries
from rebuild import (Build,EndShape,HULL,WATER,FLOOR,DECK,RIM,ANCHOR,HAWSE_START,HAWSE_END,
                     HAWSE_BOTTOM,ordered_cube,ordered_loop,unit,ORDERS)


FINAL=HERE/'施里芬_船体阶段1_V6.na'
SHOULDER=5
DECK_COLOR='636A6C'
SHELL_COLOR='6F7275'
PLATE=.085
BOW_WINDOW=(4.49,6.20,132.55,135.37)
PREFAB=PROJECT/'work/grozovoi_v12/native.npz'


class Edit(Build):
    def __init__(self):
        super().__init__()
        self.by_id,self.original_groups=load(INPUT)
        prev,_=load(FORMER)
        self.instance=max(map(int,self.by_id.keys()|prev.keys()))+1
        self.attrs={g:dict(self.by_id[next(i for i in ids if i in self.by_id)].attrib)
                    for g,ids in self.original_groups.items()}

    def add(self,stage,group,vertices,color=None,wooden=False,decorative=False,standard=False):
        v=np.asarray(vertices).reshape(8,3)
        if not standard:
            v=ordered_cube(v)
        e=ng.make_vertex_hull(self.instance,v,color or SHELL_COLOR,armor=0,
                              physics=not decorative,decimals=7)
        if wooden:
            e.find('color').set('deckType','Wooden')
        self.new[stage].append((group,e));self.instance+=1
        return e

    def choose(self, rows):
        history=json.loads((V5/'Build.json').read_text(encoding='utf-8'))
        # The saved V5 section is a ruled surface. Keeping its full forward neighbor
        # avoids cutting a twisted hexahedron through a guessed transverse plane.
        line=rows[:,SHOULDER,0]
        former,_=load(FORMER)
        for g,i in history['added']['Hawse']:
            if i in self.by_id and g==ANCHOR:
                if former[i].find('color').get('hex')==DECK_COLOR:
                    v,_=ng.mesh(self.by_id[i]); lo,hi=v.min(0),v.max(0)
                    ax=np.abs(v[:,0]);
                    if not (ax.min()>=1.69988 and ax.max()<=3.66012 and lo[2]>=128.64988 and hi[2]<=133.60013):
                        continue
                self.removed['Bow'].add(i)
        for g,i in history['added']['Stern']:
            if i not in self.by_id or g not in (HULL,RIM,FLOOR,DECK,ANCHOR):
                continue
            e=self.by_id[i]; v,_=ng.mesh(e)
            z=np.interp(v[:,1],line[:,1],line[:,2]) if g==HULL else line[-1,2]
            d=v[:,2]-z
            assert d.max()<=.001 or d.min()>=-.001,(i,d.tolist())
            if d.max()<=.001 and d.min()<-.001:
                self.removed['Stern'].add(i)
        marked={i for i,e in self.by_id.items() if tagged(e)}
        assert marked<=self.removed['Stern']|self.removed['Bow'],marked-(self.removed['Stern']|self.removed['Bow'])

    def export(self,path,stages):
        root=ET.parse(INPUT).getroot();ship=root.find('ship');pg=ship.find('partGroups')
        deleted=set().union(*(self.removed[s] for s in stages)); by_group=defaultdict(list)
        for e in ship.findall('part'):
            if e.get('instanceId') in deleted:
                ship.remove(e)
        for s in stages:
            for g,e in self.new[s]:
                ship.insert(list(ship).index(pg),copy.deepcopy(e));by_group[g].append(e.get('instanceId'))
        for g in pg.findall('group'):
            name=g.get('name'); keep=[i for i in g.get('ids').split(',') if i not in deleted]
            keep.extend(by_group[name]);g.set('ids',','.join(keep))
            if g.get('primary') not in keep:
                g.set('primary',keep[0])
        ship.set('description','施里芬 船体阶段1 V6'+(' / '+stages[0] if len(stages)==1 else ''))
        ET.indent(root,space='  ');ET.ElementTree(root).write(path,encoding='utf-8')
        return len(ship.findall('part'))


def cap_poly(p):
    if len(p)==3:
        a,b,c=p
        return np.array([[a,b],[c,c]])
    a,b,c,d=p
    return np.array([[a,b],[d,c]])


def panel(ship,stage,p,offset,group,color):
    p=np.asarray(p,float)
    for depth in (offset,offset+np.array([0,0,.026]),offset-np.array([0,0,.026])):
        for n in range(len(p)):
            q=cap_poly(np.roll(p,n,axis=0))
            try:
                v=ordered_cube([q,q+depth])
            except ValueError:
                continue
            return ship.add(stage,group,v,color,standard=True)
    # The outer vertices stay on the OBJ. For nearly tangent skin triangles the
    # inward normal supplies thickness without changing any exposed edge.
    normal=unit(np.cross(p[1]-p[0],p[2]-p[0])); sign=1 if normal@offset>=0 else -1
    for a in range(len(p)):
        q=cap_poly(np.roll(p,a,axis=0))
        try:
            v=ordered_cube([q,q+sign*normal*.078])
        except ValueError:
            continue
        return ship.add(stage,group,v,color,standard=True)
    raise ValueError(f'No closed native encoding for surface {stage}: {p.round(5).tolist()}')


def preserve_diagonal(q,offset):
    exterior=cap_poly(q).reshape(-1,3)
    v=np.r_[exterior,exterior+offset][ORDERS]
    src={frozenset((0,1,3)),frozenset((0,2,3))}
    face_map=ORDERS[:,ng.F]
    shared=[]
    for faces in face_map:
        on={frozenset(t) for t in faces if max(t)<4}
        shared.append(on==src)
    tt=v[:,ng.F]
    n=np.cross(tt[:,:,1]-tt[:,:,0],tt[:,:,2]-tt[:,:,0]); front=n[:,:2].sum(1)
    volume=np.einsum('ijk,ijk->ij',tt[:,:,0]-v.mean(1)[:,None],n).sum(1)/6
    offset_z=v[:,:4,2].mean(1)-v[:,4:,2].mean(1)
    normals=n.reshape(len(v),6,2,3)
    bends=np.einsum('ijk,ijk->ij',normals[:,:,0],normals[:,:,1])
    good=np.asarray(shared)&(volume>1.e-8)&(offset_z>1.e-6)&(front[:,2]>1.e-8)&(bends.min(1)>=-1.e-9)
    if not good.any():
        return None
    score=front[:,2]/np.maximum(1.e-9,np.linalg.norm(front,axis=1))
    return v[np.argmax(np.where(good,score,-np.inf))]


def close_surface(ship,stage,surface,offset,group,color):
    # Two source triangles may share one native 701. Test the readback topology
    # as well as volume/orientation. Both actual exterior source faces must survive.
    t=np.array(surface); keys=np.rint(t*100000).astype(np.int64); edges=defaultdict(list)
    for i,q in enumerate(keys):
        for a,b in ((0,1),(1,2),(2,0)):
            edge=tuple(sorted((tuple(q[a]),tuple(q[b]))));edges[edge].append((i,a,b))
    proposals=[]
    for key,pair in edges.items():
        if len(pair)!=2:
            continue
        (i,a,b),(j,c,d)=pair
        p=t[i];q=t[j]
        n1=np.cross(p[1]-p[0],p[2]-p[0]);n2=np.cross(q[1]-q[0],q[2]-q[0])
        n1/=np.linalg.norm(n1);n2/=np.linalg.norm(n2)
        cosine=abs(n1@n2)
        if cosine<.76:
            continue
        face=np.array([p[a],p[3-a-b],p[b],q[3-c-d]])
        sides=np.roll(face,-1,axis=0)-face
        convex=np.cross(sides,np.roll(sides,-1,axis=0))@n1
        if not (np.all(convex>1.e-8) or np.all(convex<-1.e-8)):
            continue
        proposals.append((cosine,i,j,face))
    kept=[]; used=set()
    for _,i,j,face in sorted(proposals,key=lambda x:-x[0]):
        if i in used or j in used:
            continue
        depth=offset(face) if callable(offset) else offset
        v=preserve_diagonal(face,depth)
        if v is None:
            continue
        e=ship.add(stage,group,v,color,standard=True)
        kept.append(e.get('instanceId'));used.update((i,j))
    for i,face in enumerate(t):
        if i in used or np.linalg.norm(np.cross(face[1]-face[0],face[2]-face[0]))<1.8e-6:
            continue
        e=panel(ship,stage,face,offset(face) if callable(offset) else offset,group,color)
        kept.append(e.get('instanceId'))
    return kept,len(used)//2


def copied(ship,stage,mesh,planes,transform,offset,group,color,extra=None,carve=None):
    source_polys=polygons(mesh,planes)
    surface=[]
    for raw in source_polys:
        pieces=extra(raw) if extra is not None else [raw]
        for p in pieces:
            t=np.array([transform(x) for x in p])
            if carve is None:
                surface.extend(triangles([t]))
            else:
                for triangle in triangles([t]):
                    surface.extend(triangles(carve(triangle)))
    original_count=len(surface)
    surface,merged,worst=simplify_flat_fans(surface,.0038)
    kept,paired=close_surface(ship,stage,surface,offset,group,color)
    return dict(input_triangles=original_count,native_pieces=len(kept),paired_shared_edges=paired,
                planar_redundant_vertices=merged,approximation_max_m=worst,ids=kept)


def pipe_mesh(e):
    cache=np.load(PREFAB)
    val=lambda name:np.array([float(e.find(name).get(a)) for a in 'xyz'])
    v=(cache['v1148']*val('scale')) @ ng.rotation(e.find('rotation')).T + val('position')
    return v,cache['f1148']


def pipe(ship,stage,a,b,diameter):
    a,b=np.asarray(a),np.asarray(b)
    y=unit(b-a); x=np.array([1.,0,0]); x=unit(x-y*(x@y)); z=np.cross(x,y)
    e=ship.add_stock(stage,ANCHOR,1148,(a+b)*.5,np.stack([x,y,z],axis=1),
                     [diameter,np.linalg.norm(b-a),diameter],'464744')
    e.set('ignorePhysics','true')
    return dict(instance=e.get('instanceId'),endpoints_m=[a.tolist(),b.tolist()],diameter_m=diameter)


def cylinder_relief(a,b,r,start=.10,stop=.05,depth=None):
    v=unit(b-a); k=unit(np.cross(v,[1.,0,0])); l=np.cross(v,k)
    normals=[math.cos(t)*k+math.sin(t)*l for t in np.linspace(0,2*np.pi,8,endpoint=False)]
    spans=[(n,r+n@a) for n in normals]+[(-v,-(v@a+start)),(v,v@b-stop)]
    if depth is not None:
        spans=[(n,d+max(0.,float(-n@depth))) for n,d in spans]

    def partition(poly,n,d,out):
        result=[]
        for p,q in zip(poly,np.roll(poly,-1,axis=0)):
            a=d-p@n;b=d-q@n
            if a*out>=-1.e-8:
                result.append(p)
            if a>1.e-8 and b<-1.e-8 or a<-1.e-8 and b>1.e-8:
                result.append(p+(q-p)*a/(a-b))
        return np.array(result)

    def carve(poly):
        if any(np.all(poly@n>d-1.e-7) for n,d in spans):
            return [poly]
        result=[];interior=poly
        for n,d in spans:
            inside=partition(interior,n,d,1);outside=partition(interior,n,d,-1)
            if len(outside)>=3:
                result.append(outside)
            if len(inside)<3:
                break
            interior=inside
        if len(result)<2:
            return result
        # Joining fragments on the exact same source triangle removes the extra
        # radial subdivisions created by clipping against the tube planes.
        from shapely import Polygon,union_all,constrained_delaunay_triangles
        x=unit(poly[1]-poly[0]); n=unit(np.cross(x,poly[2]-poly[0]));y=np.cross(n,x)
        m=np.stack([x,y],axis=1); o=poly[0]
        merged=union_all([Polygon((p-o)@m) for p in result],grid_size=.000001)
        group=constrained_delaunay_triangles(merged)
        return [np.asarray(g.exterior.coords)[:-1]@m.T+o for g in group.geoms if g.area>1.e-7]
    def intersects(p):
        if any(np.all(p@n>d-1.e-7) for n,d in spans):
            return False
        for n,d in spans:
            p=partition(p,n,d,1)
            if len(p)<3:
                return False
        return sum(np.linalg.norm(np.cross(t[1]-t[0],t[2]-t[0])) for t in triangles([p]))>1.e-7
    return carve,intersects


def refit_bow_mouth(ship,hull,planes,warp,offset,a,b):
    direction=unit(b-a)
    carve,hits=cylinder_relief(a,b,.248,start=-.16,stop=.05,depth=offset)
    geometry=list(triangles([np.array([warp(p) for p in f]) for f in polygons(hull,planes)]))
    kept=[];recover=[]
    for t in geometry:
        if not hits(t):
            kept.append(t)
            continue
        patch=[f for f in triangles(carve(t)) if np.linalg.norm(np.cross(f[1]-f[0],f[2]-f[0]))>.000036]
        if patch:
            visible_area=sum(abs(np.cross(p[1]-p[0],p[2]-p[0])[0]) for p in patch)
            recover.append((visible_area/len(patch),patch))
    estimate=0
    for _,patch in sorted(recover,key=lambda x:-x[0]):
        if estimate+len(patch)<=24:
            kept.extend(patch)
            estimate+=len(patch)
    ids,paired=close_surface(ship,'Bow',kept,offset,ANCHOR,SHELL_COLOR)
    frame_a=unit(np.cross(direction,[1.,0,0]));frame_b=np.cross(direction,frame_a)
    frame=np.stack([frame_a,frame_b],axis=1)
    loops=edge_loops(kept)
    eligible=[e for e in loops if (np.ptp(e[:,1])<1.62 and np.ptp(e[:,2])<2.80)]
    if len(eligible)==1:
        rim=eligible[0];p=(rim-a)@frame
        radius=np.linalg.norm(p,axis=1)
        if radius.min()>.233:
            end=a+direction*.208; inner=end+(p/radius[:,None])@frame.T*.219
            for i in range(len(rim)):
                j=(i+1)%len(rim)
                pts=np.array([rim[i],rim[j],inner[j],inner[i]])
                ids.append(panel(ship,'Bow',pts,direction*.075,ANCHOR,'616564').get('instanceId'))
    print('bow relief triangles',len(geometry),len(kept),'boundary',[len(p) for p in loops],'seat',len(eligible))
    return dict(input_triangles=len(geometry),native_pieces=len(ids),paired_shared_edges=paired,ids=ids,
                clipped_surface_triangles=estimate)


def cap_flange(ship,stage,opening,axis=(0,0,1)):
    # The source raised rim is a small, solid angular coaming around the chain inlet.
    # Each segment is a complete prism with a 55 mm wall and a 108 mm rise.
    rim=ordered_loop(opening,(0,2)); center=rim.mean(0); records=[]
    if len(rim)>10:
        h=np.vstack([rim,rim[:1]])
        d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(h[:,[0,2]],axis=0),axis=1))]
        steps=np.linspace(0,d[-1],9)[:-1]
        rim=np.stack([np.interp(steps,d,h[:,j]) for j in range(3)],axis=1)
    inner=rim.copy(); outward=inner-center; outward[:,1]=0
    outward/=np.linalg.norm(outward,axis=1)[:,None]
    outer=inner+outward*.085
    for i in range(len(inner)):
        j=(i+1)%len(inner)
        p=np.array([inner[i],inner[j],outer[j],outer[i]])+np.array([0,-.006,0])
        e=panel(ship,stage,p,np.array([0,.108,0]),ANCHOR,'62676A')
        records.append(e.get('instanceId'))
    return records


def deck_pipe_seat(ship,stage,outline,pipe_ref):
    # The source opening flares above the circular tube. Extend its wall down
    # to a solid seat, keeping the circular passage clear through the joint.
    a,b=np.asarray(pipe_ref['endpoints_m']);axis=unit(b-a)
    u=unit(np.cross(axis,[1.,0,0]));v=np.cross(axis,u)
    axes=np.stack([u,v],axis=1)
    center=b-.018*axis
    p=np.asarray(outline);r=(p-center)@axes
    p=p[np.argsort(np.arctan2(r[:,1],r[:,0]))]
    radius=pipe_ref['diameter_m']*.53
    ids=[]
    for start,end in zip(p,np.roll(p,-1,axis=0)):
        us,ue=(np.array([start,end])-center)@axes
        angle=math.acos(np.clip(unit(us)@unit(ue),-1.,1.))
        count=max(1,math.ceil(angle/math.radians(57)))
        edge=np.linspace(start,end,count+1)
        inner=center+np.array([unit(t) for t in (edge-center)@axes])@axes.T*radius
        for i in range(count):
            face=[edge[i],edge[i+1],inner[i+1],inner[i]]
            ids.append(panel(ship,stage,face,-axis*.066,ANCHOR,'62676A').get('instanceId'))
    return ids


def guide_block(ship,stage,a,b,span,height):
    # Short solid cheeks leave the center corridor clear for the user's chain.
    center=(a+b)*.5; d=b-a; d[1]=0; d=unit(d)
    outward=np.cross([0,1,0],d)
    q=[center+d*s+outward*t for s,t in ((-.17,-span/2),(.17,-span/2),(.17,span/2),(-.17,span/2))]
    return panel(ship,stage,np.asarray(q),np.array([0,height,0]),ANCHOR,'62676A').get('instanceId')


def bow_works(ship,hull,deck,rows):
    z0,z1=HAWSE_START,HAWSE_END
    subset=(rows[-1,:,0,2]>=z0-1.e-6)&(rows[-1,:,0,2]<=z1+1.e-6)
    r=rows[:,subset]; ynodes=r[:,0,0,1]; k=int(np.argmin(abs(ynodes-HAWSE_BOTTOM)))
    zbase=r[-1,:,0,2]; ys0,ys1,zs0,zs1=BOW_WINDOW
    ol=boundaries(hull); dl=boundaries(deck)
    stages=[]
    for side,index in ((-1,0),(1,1)):
        first=ship.instance; top=r[-1,:,index]; y_top=lambda z:np.interp(z,zbase,top[:,1])
        rim_width=lambda x:min(.4,abs(x)*.32)
        total_half=lambda z:abs(np.interp(z,zbase,top[:,0]))
        deck_edge=lambda z:total_half(z)-rim_width(total_half(z))
        def outer_x(y,z):
            q=cut(hull,2,z+1.e-7)
            hits=crossings(q,1,[y],0)[0]*side
            return max(hits,default=total_half(z))

        def side_at(y,z):
            if y==10.:
                return np.array([side*total_half(z),y_top(z),z])
            if abs(y-HAWSE_BOTTOM)<1.e-7:
                return np.array([np.interp(z,zbase,r[k,:,index,0]),y,z])
            if abs(z-z0)<1.e-7 or abs(z-z1)<1.e-7:
                edge=r[k:,0 if abs(z-z0)<1.e-7 else -1,index]
                return np.array([np.interp(y,edge[:,1],edge[:,0]),y,z])
            if ys0+1.e-7<y<ys1-1.e-7 and (abs(z-zs0)<1.e-7 or abs(z-zs1)<1.e-7):
                x=np.interp(y,[ys0,ys1],[outer_x(ys0,z),outer_x(ys1,z)])
                return np.array([side*x,y,z])
            return np.array([side*outer_x(y,z),y,z])

        body_y=np.unique(np.r_[ynodes[k:-1],ys0,ys1,10.])
        sparse_z=np.array([z0,131.33333,zs0,zs1,z1]); dense_z=np.unique(np.r_[sparse_z,zbase])

        def edgepoint(y,z,base):
            if y in (HAWSE_BOTTOM,10):
                return side_at(y,z)
            nodes=np.array([side_at(y,q) for q in base]);
            return np.array([np.interp(z,base,nodes[:,i]) for i in range(3)])

        th=np.array([-side*PLATE,0,0]); slab=np.array([0,-.109,0])
        if abs(sparse_z[1]-zbase[2])<.1:
            sparse_z[1]=zbase[2];dense_z=np.unique(np.r_[sparse_z,zbase])
        for a,b in zip(body_y,body_y[1:]):
            zlist=dense_z if a==HAWSE_BOTTOM or b==10. else sparse_z
            for c,d in zip(zlist,zlist[1:]):
                if ys0<=a<b<=ys1 and zs0<=c<d<=zs1:
                    continue
                p=[edgepoint(a,c,sparse_z),edgepoint(a,d,sparse_z),edgepoint(b,d,sparse_z),edgepoint(b,c,sparse_z)]
                panel(ship,'Bow',p,th,ANCHOR,SHELL_COLOR)

        def warp_side(p):
            q=p.copy(); y,z=p[1:];tol=.000002
            if abs(y-ys0)<tol or abs(y-ys1)<tol:
                q=edgepoint(ys0 if y<5.1 else ys1,z,sparse_z)
            elif abs(z-zs0)<tol or abs(z-zs1)<tol:
                qz=zs0 if z<134 else zs1
                yy=body_y[(body_y>=ys0)&(body_y<=ys1)]
                q[0]=np.interp(y,yy,[side_at(t,qz)[0] for t in yy])
            return q

        def split_side(poly):
            if not any(np.isclose(poly[:,2],z,atol=2.e-6,rtol=0).any() for z in (zs0,zs1)):
                return [poly]
            from mesh_patch import clip
            result=[poly]
            for y in body_y[(body_y>ys0)&(body_y<ys1)]:
                updated=[]
                for p in result:
                    if p[:,1].min()<y-1.e-7 and p[:,1].max()>y+1.e-7:
                        updated+= [clip(p,1,y,s) for s in (-1,1)]
                    else:
                        updated.append(p)
                result=updated
            return result

        mouth=next(q for q in ol if len(q)==8 and q[:,0].mean()*side>0)
        exit=next(q for q in dl if len(q)==5 and q[:,0].mean()*side>0).copy()
        exit[:,1]=np.array([y_top(z)+.11 for z in exit[:,2]])
        c0,c1=mouth.mean(0),exit.mean(0)
        walls=refit_bow_mouth(ship,hull,[(0,0,side),(1,ys0,1),(1,ys1,-1),(2,zs0,1),(2,zs1,-1)],warp_side,th,c0,c1)
        raw_rim=next(p for p in dl if len(p)==36)

        def source_deck_half(z):
            return max(abs(crossings(np.stack([raw_rim,np.roll(raw_rim,-1,axis=0)],axis=1),2,[z],0)[0]),default=deck_edge(z))

        # Use clipped source deck triangles. Only vertices at the existing rim or a station
        # boundary are aligned to the retained deck format. The opening plan stays in source X/Z.
        def warp_deck(p):
            q=p.copy();z=q[2];x=abs(q[0]); cap=source_deck_half(z);target=deck_edge(z)
            depth=np.clip((x-(cap-.62))/.62,0.,1.)
            q[0]=side*(x+(target-cap)*depth)
            q[1]=y_top(z)+.11
            return q

        def split_roof(poly):
            from mesh_patch import clip
            ps=[poly]
            for z in zbase[1:-1]:
                nxt=[]
                for p in ps:
                    if p[:,2].min()<z-1.e-7 and p[:,2].max()>z+1.e-7:
                        nxt.extend(clip(p,2,z,d) for d in (-1,1))
                    else:
                        nxt.append(p)
                ps=nxt
            return ps

        def local_deck(p):
            q=p.copy();q[1]=y_top(q[2])+.11
            return q

        ceiling=copied(ship,'Bow',deck,[(0,1.70*side,side),(0,3.66*side,-side),(2,128.65,1),(2,133.60,-1)],
                       local_deck,slab,ANCHOR,DECK_COLOR)
        u=unit(c1-c0)
        channel=pipe(ship,'Bow',c0+u*.21,c1-u*.23,.43)
        collar=cap_flange(ship,'Bow',exit)
        seat=deck_pipe_seat(ship,'Bow',exit,channel)
        for s in (-1,1):
            q=c1.copy();q[0]+=s*.41;q[2]-=1.70;q[1]=y_top(q[2])+.10
            collar.append(guide_block(ship,'Bow',q+[-.03,0,-.15],q+[.03,0,.15],.155,.17))
        stages.append(dict(stage='Bow',side=side,pipe=channel,mouth=mouth.tolist(),exit=exit.tolist(),
                           source_faces=walls,deck_faces=ceiling,raised_ids=collar,pipe_seat_ids=seat,
                           ids=list(map(str,range(first,ship.instance)))))
    return stages


def stern_works(ship,hull,deck,liner,rows):
    first=ship.instance; anchor=rows[:,SHOULDER,0]; base=rows[0,SHOULDER:,1]
    base=base[base[:,2].argsort()]; cut_z=-130.90; start_deck_y=anchor[-1,1]+.11
    raw_edges=next(q for q in boundaries(deck) if len(q)==36)
    raw_deck_plane=cut(deck,2,cut_z).reshape(-1,3)
    raw_y_start=np.median(raw_deck_plane[:,1])
    z_deck_start=anchor[-1,2]
    z_remap=lambda z,y:z+np.clip((z-(cut_z-3.55))/3.55,0,1)*(seam(y,2)-cut_z)

    def seam(y,axis):
        return np.interp(y,anchor[:,1],anchor[:,axis])

    def warp_hull(p):
        q=p.copy();x,y,z=p; side=np.sign(x)
        w=np.clip((z-(cut_z-3.55))/3.55,0,1)
        q[2]=z_remap(z,y)
        if abs(z-cut_z)<2.e-6:
            q[0]=side*abs(seam(y,0))
        if abs(y-1.54)<2.e-6:
            q[0]=side*np.interp(q[2],base[:,2],base[:,0])
        near_top=np.clip((y-5.28)/.15,0,1)
        q[1]=y+(start_deck_y-raw_y_start)*w*near_top
        return q

    def split_shoulder(poly):
        seam=lambda p:abs(p[2]-cut_z)<2.e-6
        result=[]
        for a,b in zip(poly,np.roll(poly,-1,axis=0)):
            result.append(a)
            if seam(a) and seam(b) and abs(a[1]-b[1])>1.e-6:
                values=(anchor[1:-1,1]-a[1])/(b[1]-a[1])
            elif abs(a[1]-1.54)<2.e-6 and abs(b[1]-1.54)<2.e-6 and abs(a[2]-b[2])>1.e-6:
                raw=np.array([cut_z-8.,cut_z-3.55,cut_z]); target=z_remap(raw,1.54)
                values=(np.interp(base[:,2],target,raw)-a[2])/(b[2]-a[2])
            else:
                values=[]
            result.extend(a+(b-a)*f for f in sorted(values) if .000002<f<.999998)
        pivot=next((i for i,p in enumerate(result) if not seam(p) and abs(p[1]-1.54)>2.e-6),0)
        return [np.array(result[pivot:]+result[:pivot])]

    def shell_thickness(face):
        c=face.mean(0); n=unit(np.cross(face[1]-face[0],face[2]-face[0])); o=np.array([c[0],max(0,c[1]-5.)*2.,-1.2])
        if np.dot(n,o)<0:
            n=-n
        return -n*.106

    shell=copied(ship,'Stern',hull,[(1,1.54,1),(2,cut_z,-1)],warp_hull,shell_thickness,HULL,SHELL_COLOR,extra=split_shoulder)

    def stern_edge(z):
        closed=np.stack([raw_edges,np.roll(raw_edges,-1,axis=0)],axis=1)
        x=crossings(closed,2,[z],0)[0]
        return np.max(abs(x)) if len(x) else .08

    def remap_z(z):
        w=np.clip((z-(cut_z-3.55))/3.55,0,1)
        return z+(z_deck_start-cut_z)*w

    def warp_deck(p,steel=False):
        q=p.copy();x,y,z=p;side=np.sign(x); h=stern_edge(z)
        f=np.clip((abs(x)-(h-.55))/.55,0,1)
        w=np.clip((z-(cut_z-3.55))/3.55,0,1)
        edge=h+(abs(anchor[-1,0])-h)*w if abs(z-cut_z)<2.e-6 else h
        margin=0. if steel else min(.36,h*.66)
        q[0]=side*(abs(x)+(edge-h-margin)*f)
        q[1]=y+(start_deck_y-raw_y_start)*w
        q[2]=remap_z(z)
        return q

    new_before=len(ship.new['Stern'])
    wood=copied(ship,'Stern',deck,[(2,cut_z,-1)],warp_deck,np.array([0,-.11,0]),FLOOR,'AA9575')
    for group,e in ship.new['Stern'][new_before:]:
        e.find('color').set('deckType','Wooden')

    from mesh_patch import clip
    outline=raw_edges[np.argsort(np.arctan2(raw_edges[:,2]-raw_edges[:,2].mean(),raw_edges[:,0]))]
    # Join the deck facing to the shell with a real rim along the clipped source edge.
    trimmed=[]
    for a,b in zip(outline,np.roll(outline,-1,axis=0)):
        pa,pb=a.copy(),b.copy()
        if min(pa[2],pb[2])>cut_z:
            continue
        if max(pa[2],pb[2])>cut_z:
            c=pa+(pb-pa)*((cut_z-pa[2])/(pb[2]-pa[2]))
            if pa[2]>cut_z:
                pa=c
            else:
                pb=c
        if np.linalg.norm(pa-pb)>.02:
            trimmed.append((pa,pb))
    rim_ids=[]
    for a,b in trimmed:
        p=np.array([warp_deck(a),warp_deck(b),warp_deck(b,True),warp_deck(a,True)])
        if np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))<.00003:
            continue
        e=panel(ship,'Stern',p,np.array([0,-.11,0]),RIM,SHELL_COLOR)
        rim_ids.append(e.get('instanceId'))

    opening=next(p for p in boundaries(hull) if len(p)==6)
    deck_open=next(p for p in boundaries(deck) if len(p)==6)
    underside=min((p for p in boundaries(liner) if len(p)==16),key=lambda p:p[:,1].mean())
    exit=np.array([warp_deck(q) for q in deck_open])
    a=underside.mean(0);b=exit.mean(0);u=unit(b-a)
    channel=pipe(ship,'Stern',a+u*.145,b-u*.24,.225)
    collar=cap_flange(ship,'Stern',exit)
    seat=deck_pipe_seat(ship,'Stern',exit,channel)
    forward=b.copy();forward[2]+=.84;forward[1]=b[1]-.012
    for x in (-.28,.28):
        q=forward+[x,0,0]
        collar.append(guide_block(ship,'Stern',q-[0,0,.11],q+[0,0,.11],.12,.145))
    return dict(stage='Stern',side=0,pipe=channel,mouth=opening.tolist(),exit=exit.tolist(),
                source_faces=shell,deck_faces=wood,raised_ids=collar,pipe_seat_ids=seat,rim_ids=rim_ids,
                ids=list(map(str,range(first,ship.instance))))


def main():
    ship=Edit();b,fd,s,ad,tube=source()
    stations=np.load(V5/'Stations.npz');ship.choose(stations['stern'])
    result=bow_works(ship,b,fd,stations['bow'])
    result.append(stern_works(ship,s,ad,tube,stations['stern']))
    for path,stages in ((HERE/'Schlieffen_V6_Bow.na',['Bow']),(HERE/'Schlieffen_V6_Stern.na',['Stern']),(FINAL,['Bow','Stern'])):
        print(path.name,ship.export(path,stages))
    print('Region count',[(s,len(r),len(ship.removed[s])) for s,r in ship.new.items()]);
    print('New skin counts',[(q['stage'],q['side'],q['source_faces']['native_pieces'],q['deck_faces']['native_pieces']) for q in result])
    (HERE/'Build.json').write_text(json.dumps(dict(regions=result,removed={k:sorted(v,key=int) for k,v in ship.removed.items()},
         added={k:[(g,e.get('instanceId')) for g,e in v] for k,v in ship.new.items()},input_hash=sha(INPUT)),
         ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
