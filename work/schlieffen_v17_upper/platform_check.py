import json
import numpy as np
from shapely.geometry import Polygon,MultiPoint
from shapely.ops import unary_union

from model17 import FILE,HERE,HULL,WOOD,FLOOR,RIM,BODY,STACK,read_full,ng
from inspect_inputs import cut


def contact(p,g,m,plan):
    supported=set()
    groups={}
    # Use each native part's actual horizontal section on the underside
    # of the platform, intersected with its own final walkable polygon.
    indexes=(HULL,FLOOR,WOOD,RIM,BODY,STACK)
    owners={i:k for k in indexes for i in g[k] if i in m and m[i] is not None}
    ts={}
    limits={}
    for i in owners:
        v,f=m[i]
        t=v[f]
        ts[i]=t
        limits[i]=(v.min(0),v.max(0))
    answer=[]
    for row in plan["platforms"]:
        poly=Polygon(row["outline"],row["holes"])
        y=row["level"]
        ids=set(row["parts"])
        bottoms=[m[i][0][:,1].min() for i in ids]
        base=min(bottoms)
        x0,z0,x1,z1=poly.bounds
        hit=[]
        for i,(a,b) in limits.items():
            if i in ids or a[0]>x1 or b[0]<x0 or a[2]>z1 or b[2]<z0:
                continue
            if a[1]>=base or b[1]<base-.028:
                continue
            finding=max(a[1]+.000025,min(base,b[1]-.000025))
            if finding>a[1] and finding<b[1]:
                q=cut(ts[i],1,finding).reshape(-1,3)
                if len(q)>=3:
                    patch=MultiPoint(q[:,[0,2]]).convex_hull
                    area=patch.intersection(poly).area
                    if area>.010:
                        hit.append((i,round(area,4)))
        answer.append(dict(name=row["name"],datum=base,area=float(sum(d[1] for d in hit)),
                           braces=[i for i,a in sorted(hit,key=lambda x:-x[1])[:10]],parts=row["parts"]))
    return answer


if __name__=="__main__":
    _,p,g,m=read_full(FILE)
    d=json.loads((HERE/"build.json").read_bytes())
    q=contact(p,g,m,d)
    for r in q:
        print(r)

