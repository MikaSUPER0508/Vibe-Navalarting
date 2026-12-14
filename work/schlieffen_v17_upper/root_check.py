import json
import numpy as np
from model17 import *
from check17 import ray_table

def roots(p,g,m,plan):
    boxes=[]
    ids=[]
    for group in (FLOOR,WOOD,RIM,HULL,BODY,STACK):
        for i in g[group]:
            if m[i] is not None:
                v,f=m[i];boxes.append(v[f]);ids.append(i)
    combined=np.concatenate(boxes)
    exclude=set()
    for q in plan["platforms"]:
        exclude.update(q["supports"])
    e=ray_table(np.concatenate([t for i,t in zip(ids,boxes) if i not in exclude]))
    re=[]
    for platform in plan["platforms"]:
        for i in platform["supports"]:
            v,f=m[i]
            role=plan["new"][str(i)][1]
            if role.endswith("斜承托"):
                o=v.mean(0)
                _,_,basis=np.linalg.svd(v-o)
                n=basis[0]*np.sign(basis[0,1])
                k=((v-o)@n).argsort()
                pos=v[k[:4]].mean(0)
            else:
                vv=v[abs(v[:,1]-v[:,1].min())<1e-4]
                pos=vv.mean(0)
            y=e(pos[0],pos[2],pos[1]+.20)
            if not np.isfinite(y) or y<pos[1]-.09:
                re.append((i,role,pos.round(3).tolist(),round(y,3)))
    return re

if __name__=="__main__":
    _,p,g,m=read_full(FILE)
    j=json.loads((HERE/"build.json").read_bytes())
    r=roots(p,g,m,j)
    print("attachments that need checking",len(r))
    for v in r[:80]:
        print(v)

