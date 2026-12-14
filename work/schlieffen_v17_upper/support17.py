import numpy as np
from shapely.geometry import MultiPoint,Point
from shapely.ops import nearest_points

from model17 import BODY,FLOOR,HULL,RIM,WOOD,STACK,ng,unit,GRAY
from inspect_inputs import cut


def weld_braces(e):
    kinds=(FLOOR,WOOD,RIM,HULL,BODY,STACK)
    listed=tuple(e.plan.get("brace_anchors",[]))
    omit={q["id"] for q in listed}
    geometry=[]
    for i in e.mesh_members(kinds)-omit:
        t=e.tris(i)
        if t is not None:
            geometry.append((i,t.min((0,1)),t.max((0,1)),t))
    contacts=[]
    for r in listed:
        a,b=np.array(r["a"]),np.array(r["b"])
        x,y,z=a
        point=Point(x,z)
        chosen=None
        best=3.30
        interested=[(i,lo,hi,tri) for i,lo,hi,tri in geometry
                    if (hi[[0,2]]>np.array([x,z])-3.5).all()
                    and (lo[[0,2]]<np.array([x,z])+3.5).all() and lo[1]<b[1]-.25]
        for i,lo,hi,t in interested:
            if not lo[1]+.01<y+.015<hi[1]-.01:
                continue
            v=cut(t,1,y+.015).reshape(-1,3)
            if len(v)<3:
                continue
            p=MultiPoint(v[:,[0,2]]).convex_hull
            if p.area<=.012:
                continue
            d=point.distance(p)
            if d<best:
                edge=nearest_points(point,p)[1]
                if d>.0001:
                    # Embed the root inside the target wall towards its
                    # effective centroid and keep the visible end fixed.
                    toward=unit(np.array(p.centroid.coords[0])-np.array(edge.coords[0]))
                    q=np.array(edge.coords[0])+toward*.081
                else:
                    q=np.array(edge.coords[0])
                best=d
                chosen=(np.array([q[0],y,q[1]]),i)
        if chosen is None or best>.70:
            stacked=[]
            for i,lo,hi,t in interested:
                for xx in (x,x*.82,x*.66,x*.52):
                    if not lo[0]-.00001<=xx<=hi[0]+.00001 or not lo[2]-.00001<=z<=hi[2]+.00001:
                        continue
                    hits=ng.ray_hits(np.array([xx,y+.17,z]),np.array([0.,-1.,0.]),t)
                    if len(hits):
                        high=y+.17-hits.min()
                        if high>=y-8. and high<b[1]-.21:
                            stacked.append((abs(xx-x)*.32+abs(y-high)*.63,np.array([xx,high-.045,z]),i))
            if stacked:
                item=min(stacked,key=lambda q:q[0])
                if chosen is None or item[0]<best:
                    _,q,i=item
                    chosen=(q,i)
        if chosen is None:
            raise ValueError(("brace root",r))
        q,base=chosen
        if np.linalg.norm(q-a)>.000018:
            i=r["id"]
            group,role,old=e.new[i]
            temp=e.beam(group,q,b,r["width"],r["depth"],role,GRAY,5)
            e.plan["brace_anchors"].pop()
            val=e.new.pop(temp)
            val[2].set("instanceId",str(i))
            e.new[i]=val
            e.intended[i]=e.intended.pop(temp)
        contacts.append(dict(part=r["id"],mated_part=base,root=q.tolist(),
                             change_m=float(np.linalg.norm(q-a))))
    e.plan["brace_contacts"]=contacts

