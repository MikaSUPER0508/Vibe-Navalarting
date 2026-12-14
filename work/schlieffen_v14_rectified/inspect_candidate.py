import json
import numpy as np
from stage import *
from check import ring_joins
from check_shape import grade
from path_check import segment_probes
from verify import read_geometry
from proof import seams_at,outboard


def rmain():
    j=json.loads((HERE/"build.json").read_bytes())
    _,p,g,m=read_full(CANDIDATE)
    _,q,h,n=read_full(INPUT)
    print("geometry",read_geometry(p,m,j))
    print("ring",ring_joins(p,j["openings"]))
    tests=segment_probes(m,j["openings"])
    for row in tests:
        print(row["name"], [[q["length_m"], [(k,v["blocked"]) for k,v in q["probes"].items()]] for q in row["segments"]])
    print("aft before",grade(n,V13["stern"]["ids"]))
    print("aft after",grade(m,j["stern"]["ids"]))
    for label,mesh,groups in (("before",n,h),("after",m,g)):
        shell=groups[HULL]+groups[RIM]+groups[FLOOR]+groups[WOOD]
        for y,z in [(3.0775,np.linspace(97.8002,113.9998,210)),(5.5,np.linspace(91.6602,97.7998,100))]:
            a=seams_at(mesh,shell,y,True)
            b=seams_at(mesh,shell,y,False)
            for k in (1.,-1.):
                a0=outboard(a,z,k)
                b0=outboard(b,z,k)
                e=np.linalg.norm(a0-b0,axis=1)
                print("yellow",label,y,k,np.nanmax(e),int(np.isfinite(e).sum()),"of",len(e))

if __name__=="__main__":
    rmain()

