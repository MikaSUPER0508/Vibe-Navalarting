import numpy as np

from model17 import ARM,ng,rvec,field
from source17 import trilon

EXAMPLES={899:38,618:2,121:33,122:34,411:35}


def armament(e,deck):
    by={}
    roles=[]
    for i in e.groups["炮座"]:
        v=e.meshes[i][0]
        center=(v.min(0)+v.max(0))*.5
        by[i]=(center,float(v[:,1].max()))
    native=e.parts
    def at_seat(i,root,yaw,code,label,sample=None):
        example=native[EXAMPLES[code]]
        if sample:
            import copy
            p=copy.deepcopy(native[sample])
            field(p,"position",root)
            field(p,"rotation",(0.,yaw,0.))
            e.modified[sample]=p
            e.groups.setdefault(ARM,[]).append(sample)
            j=sample
        else:
            j=e.stock_part(ARM,label,code,root,(0.,yaw,0.),rvec(example,"scale"),template=example)
        e.plan["weapons"].append(dict(id=j,code=code,seat=i,name=label,position=np.asarray(root).tolist(),yaw=float(yaw)))
    for i,sample,way in ((1932,38,0.),(1938,37,0.),(1936,None,180.),(1934,None,180.)):
        ctr,y=by[i]
        root=ctr.copy()
        if sample:
            root=rvec(native[sample],"position")
        else:
            root[1]=y+.292
        at_seat(i,root,way,899,"420毫米游戏炮塔",sample)
    for i in (1951,1953,1955,1959,1957,1961,1963,1965):
        ctr,y=by[i]
        side=np.sign(ctr[0])
        z=ctr[2]
        root=np.array([ctr[0],y+.5225 if z>0 else y+.5925,z])
        yaw=(0 if z>0 else 180)+15.*side
        at_seat(i,root,yaw,618,"150毫米副炮样件",2 if i==1955 else None)
    for i in range(1939,1951):
        ctr,y=by[i]
        code=121 if i<=1942 else 122
        ctr[1]=y+(-.08 if code==121 else -.030)
        at_seat(i,ctr,0. if ctr[2]>=0 else 180.,code,"105毫米高炮样件",
                33 if i==1939 else 34 if i==1944 else None)
    for s,z in ((1,20.68),(-1,20.68),(1,-19.48),(-1,-19.48)):
        x=s*14.25
        y=deck.height([x,z])[0]
        if not np.isfinite(y):
            y=5.50
        at_seat(None,[x,y-.01,z],0. if z>0 else 180.,411,"原版武备示例411",35 if s==1 and z>0 else None)
    e.plan["unmatched_weapons"]=dict(roles=["OBJ 55毫米小炮"],count=3,
          cause="V16 样件含 899、618、121、122、411。")

