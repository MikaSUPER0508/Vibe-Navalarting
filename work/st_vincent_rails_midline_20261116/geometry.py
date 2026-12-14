from pathlib import Path
import json,sys
import numpy as np
from scipy.spatial import ConvexHull,QhullError
from shapely.geometry import Point,Polygon
from shapely.strtree import STRtree

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'tools'))
import native_geometry as ng

class HeightIndex:
    def __init__(self,items):
        self.ids=[];self.tris=[];self.polys=[]
        for pid,t in items:
            t=np.array(t,float);poly=Polygon(t[:,[0,2]])
            if poly.area<=1e-9:continue
            self.ids.append(pid);self.tris.append(t);self.polys.append(poly)
        self.tree=STRtree(self.polys)
    def at(self,xz,near=None,tolerance=None):
        point=Point(xz);hits=[]
        for idx in self.tree.query(point):
            if not self.polys[idx].buffer(1e-8).covers(point):continue
            t=self.tris[idx]
            A=np.column_stack((t[1,[0,2]]-t[0,[0,2]],t[2,[0,2]]-t[0,[0,2]]))
            uv=np.linalg.solve(A,np.array(xz)-t[0,[0,2]])
            y=float(t[0,1]+uv[0]*(t[1,1]-t[0,1])+uv[1]*(t[2,1]-t[0,1]))
            if near is None or abs(y-near)<=tolerance:hits.append((y,self.ids[idx]))
        return max(hits,default=None)

class Obstacles:
    def __init__(self,meshes,skip=()):
        self.rows=[];skip=set(skip)
        for pid,(v,f) in meshes.items():
            if pid in skip:continue
            lo,hi=v.min(0),v.max(0)
            # The requested rails all stand above 5 m.
            if hi[1]<5:continue
            try:hull=ConvexHull(v)
            except QhullError:continue
            planes=np.unique(np.round(hull.equations,10),axis=0)
            self.rows.append((pid,lo,hi,planes))
        self.lows=np.array([r[1] for r in self.rows]);self.highs=np.array([r[2] for r in self.rows])
    def intervals(self,a,b,xz_radius=.03,yhalf=.5,ycenter=.62,clearance=.015):
        # Test the complete railing envelope, including post height, against
        # conservative per-part hulls. Convexity is used only for avoidance.
        a=np.array(a,float)+[0,ycenter,0];b=np.array(b,float)+[0,ycenter,0]
        pad=np.array([xz_radius+clearance,yhalf+clearance,xz_radius+clearance])
        lo=np.minimum(a,b)-pad;hi=np.maximum(a,b)+pad
        relevant=np.where(np.all(self.highs>=lo,axis=1)&np.all(self.lows<=hi,axis=1))[0]
        out=[]
        for idx in relevant:
            pid,_,_,planes=self.rows[idx]
            n=planes[:,:3]
            support=np.abs(n[:,1])*yhalf+np.linalg.norm(n[:,[0,2]],axis=1)*xz_radius+clearance
            q=n@a+planes[:,3]-support;s=n@(b-a)
            flat=np.abs(s)<1e-10
            if np.any(q[flat]>0):continue
            enter=-q[s< -1e-10]/s[s< -1e-10]
            leave=-q[s>1e-10]/s[s>1e-10]
            lower=max(0.,float(enter.max()) if len(enter) else 0.)
            upper=min(1.,float(leave.min()) if len(leave) else 1.)
            if upper>=lower:out.append((lower,upper,pid))
        return out

def complement(intervals):
    merged=[]
    for lo,hi,*_ in sorted(intervals):
        lo=max(0.,lo);hi=min(1.,hi)
        if hi<lo:continue
        if merged and lo<=merged[-1][1]+1e-8:merged[-1][1]=max(hi,merged[-1][1])
        else:merged.append([lo,hi])
    valid=[];cursor=0.
    for lo,hi in merged:
        if lo>cursor+1e-8:valid.append((cursor,lo))
        cursor=max(cursor,hi)
    if cursor<1-1e-8:valid.append((cursor,1.))
    return valid

def simplify3(points,tolerance=.008):
    points=np.array(points,float)
    if len(points)<=2:return points
    a,b=points[0],points[-1];d=b-a;dd=d@d
    if dd<1e-10:distance=np.linalg.norm(points-a,axis=1)
    else:
        t=np.clip((points-a)@d/dd,0,1)
        distance=np.linalg.norm(points-a-t[:,None]*d,axis=1)
    idx=int(np.argmax(distance))
    if distance[idx]<=tolerance:return points[[0,-1]]
    return np.vstack((simplify3(points[:idx+1],tolerance)[:-1],simplify3(points[idx:],tolerance)))
