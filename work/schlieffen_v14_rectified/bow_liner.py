import numpy as np

from edit import unit
from hawse import JOINT, Tube, connector, even_directions, frame_for
from stage import V13,ng,rvec


def bow_liner(e, op, inset=.24, taper=.33):
    old=[int(i) for i,(g,r) in V13["new"].items() if r==op["name"]+"源喉口到底管内衬"]
    assert len(old)==24
    e.remove(old,"艏锚洞内衬退入侧壳")
    part=e.parts[op["exterior"]]
    scale=rvec(part,"scale")
    frame=ng.rotation(part.find("rotation"))
    ring=Tube(rvec(part,"position"),frame,scale[[0,2]]*.5,(-scale[1]*.5,scale[1]*.5))
    s=-scale[1]*.5+.016
    start=ring.center+s*frame[:,1]
    c=e.parts[op["barrel"]]
    cframe=ng.rotation(c.find("rotation"))
    center=rvec(c,"position")
    radius=rvec(c,"scale")[[0,2]]*.5
    old_fit=np.asarray(op["joints"][1][1])
    core_s=(old_fit.mean(0)-center)@cframe[:,1]
    end=center+core_s*cframe[:,1]
    side=np.sign(start[0])
    direction=unit(end-start)
    middle=start+direction*taper-np.array([side*inset,0.,0.])
    tangent=unit(np.array([-.22*side,.42,-.92]))
    mid=frame_for(tangent,frame[:,0])
    raw=np.arange(12)*(2*np.pi/12)
    dirs=np.c_[np.cos(raw),np.sin(raw)]
    pts=ring.points(dirs,JOINT,s)
    back=ring.points(dirs,.981,s)
    side_dirs=even_directions(pts,pts.mean(0),mid,np.array([.27,.30]))
    core_dirs=even_directions(pts,pts.mean(0),cframe,radius)
    shape=Tube(middle,mid,np.array([.29,.31]),(-1.,1.))
    pin=shape.points(side_dirs,.94,0.)
    pout=shape.points(side_dirs,1.055,0.)
    aft=Tube(center,cframe,radius,(-1.,1.))
    f0=aft.points(core_dirs,JOINT,core_s)
    f1=aft.points(core_dirs,1.14,core_s)
    next_id=e.next_id
    connector(e,pts,pin,back,pout,op["name"]+"环口内接薄壁")
    connector(e,pin,f0,pout,f1,op["name"]+"缩入舷侧斜管")
    ids=list(range(next_id,e.next_id))
    for i in ids:
        e.new[i][2].find("color").set("hex","39434B")
    op["joints"][0]=[op["exterior"],pts.tolist()]
    op["joints"][1]=[op["barrel"],f0.tolist()]
    op["clear_path"]=[op["clear_path"][0],start.tolist(),middle.tolist(),end.tolist(),*op["clear_path"][3:]]
    return ids,old

