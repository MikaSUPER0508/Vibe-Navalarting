import numpy as np
from shapely.geometry import Polygon,LineString,MultiPoint
from shapely.ops import unary_union

from model17 import RAIL,GRAY,BODY,STACK
from inspect_inputs import cut
from fittings17 import Deck


def track(e,a,b,kind,cap=1.):
    a,b=np.asarray(a,float),np.asarray(b,float)
    direction=b-a
    length=float(np.linalg.norm(direction))
    if length<.33:
        return None
    code,base=(1299,2.) if length<2.72 else (1300,4.) if length<5.8 else (1301,10.)
    xy=float(np.hypot(direction[0],direction[2]))
    yaw=np.degrees(np.arctan2(direction[0],direction[2]))
    pitch=-np.degrees(np.arctan2(direction[1],xy))
    root=(a+b)*.5
    root[1]-=.033
    i=e.stock_part(RAIL,kind,code,root,(pitch,yaw,0.),(1.,cap,length/base),"55666D",physics=False)
    e.plan["rails"].append(dict(id=i,a=a.tolist(),b=b.tolist(),code=code,kind=kind))
    return i


def keep_nodes(a,tol=.037):
    if len(a)<=2:
        return a
    d=a[-1]-a[0]
    t=np.clip((a-a[0])@d/(d@d),0.,1.)
    q=np.linalg.norm(a-(a[0]+t[:,None]*d),axis=1)
    k=int(np.argmax(q))
    if q[k]>tol and 0<k<len(a)-1:
        return np.r_[keep_nodes(a[:k+1],tol)[:-1],keep_nodes(a[k:],tol)]
    return np.array([a[0],a[-1]])


def ship_rails(e,deck,max_span=5.9):
    for side in (-1.,1.):
        track_rows=[]
        # Sample real rim at 0.50 m and take the side with the more
        # outboard deck. Forecastle breaks are retained as short steps.
        for z in np.linspace(-136.47,141.70,560):
            p=deck.edge(z,side)
            if p is None:
                continue
            x=p[0]-side*.20
            val=deck.height([x,z])[0]
            if not np.isfinite(val):
                x-=side*.12
                val=deck.height([x,z])[0]
            if np.isfinite(val):
                track_rows.append([x,val,z])
        raw=np.asarray(track_rows)
        # The slightly denser rails at the sheer change keep both feet
        # native to their own deck and leave space at the vertical break.
        jumps=np.flatnonzero((abs(np.diff(raw[:,1]))>.36)|(np.diff(raw[:,2])>1.27))
        paths=np.split(raw,jumps+1)
        for rows in paths:
            if len(rows)<2:
                continue
            q=keep_nodes(rows,tol=.056)
            for a,b in zip(q,q[1:]):
                count=max(1,int(np.ceil(np.linalg.norm(b-a)/max_span)))
                nodes=np.linspace(a,b,count+1)
                nodes[:,1]=deck.height(nodes[:,[0,2]])
                for x,y in zip(nodes,nodes[1:]):
                    if np.isfinite([x,y]).all():
                        first,last=(x,y) if side>0 else (y,x)
                        track(e,first,last,"整船左舷栏杆" if side<0 else "整船右舷栏杆")


def platform_rails(e,density=9.3):
    available=[]
    for i in e.mesh_members((BODY,STACK)):
        m=e.tris(i)
        if m is not None:
            available.append((float(m[:,:,1].min()),float(m[:,:,1].max()),m))
    footprints={}
    def covered(h):
        if h not in footprints:
            seen=[]
            y=h+.31
            for lo,hi,tri in available:
                if lo+1.e-5<y<hi-1.e-5:
                    a=cut(tri,1,y).reshape(-1,3)
                    if len(a)>2:
                        p=MultiPoint(a[:,[0,2]]).convex_hull
                        if p.area>.015:
                            seen.append(p)
            footprints[h]=unary_union(seen).buffer(.043)
        return footprints[h]
    for plan in e.plan["platforms"]:
        poly=Polygon(plan["outline"])
        h=plan["level"]
        if poly.area<1.7:
            continue
        nearby=poly.buffer(-.16,join_style=2)
        if nearby.is_empty:
            continue
        for buf in getattr(nearby,"geoms",[nearby]):
            if buf.geom_type!="Polygon" or buf.area<1.1:
                continue
            short=buf.simplify(.55,preserve_topology=True)
            ring=np.array(short.exterior.coords)
            for j,(a,b) in enumerate(zip(ring,ring[1:])):
                d=np.linalg.norm(b-a)
                if d<.90:
                    continue
                # Where the rough tower or stack passes through a platform
                # there is no accessible exterior railing on that edge.
                center=(a+b)*.5
                if abs(poly.centroid.x)>3. and poly.area<18:
                    tip=max(abs(buf.bounds[0]),abs(buf.bounds[2]))
                    if abs(center[0])<tip-.56:
                        continue
                if h<22 and abs(center[0])<2.5 and (6.8<center[1]<16.85 or -14.0<center[1]<-5.10):
                    continue
                samples=np.linspace(a,b,max(1,int(np.ceil(d/density)))+1)
                for p,q in zip(samples,samples[1:]):
                    if covered(h).intersection(LineString([p,q])).length>.083:
                        continue
                    if buf.exterior.is_ccw:
                        track(e,np.r_[p[0],h,p[1]],np.r_[q[0],h,q[1]],"平台栏杆·"+plan["name"])
                    else:
                        track(e,np.r_[q[0],h,q[1]],np.r_[p[0],h,p[1]],"平台栏杆·"+plan["name"])

