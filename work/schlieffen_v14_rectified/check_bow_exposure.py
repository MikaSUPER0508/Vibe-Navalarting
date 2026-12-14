import numpy as np
from stage import *
from delivery import raster

def visible(mesh,parts,groups,op,side,published=None):
    seat=parts[op["exterior"]]
    scale=rvec(seat,"scale")
    f=ng.rotation(seat.find("rotation"))
    center=rvec(seat,"position")
    port=center+f[:,1]*scale[1]*.5
    a=np.arange(24)*(2*np.pi/24)
    circular=np.c_[np.cos(a)*.45*scale[0],np.zeros(len(a)),np.sin(a)*.45*scale[2]]@f.T+port
    cap=np.stack([np.repeat(port[None,:],len(a),axis=0),circular,np.roll(circular,-1,axis=0)],axis=1)
    old=[int(i) for i,(g,r) in V13["new"].items() if r==op["name"]+"源喉口到底管内衬"]
    if published is not None:
        old=published
    tris=[]
    color=[]
    for i in groups[HULL]+groups[HAWSE]+groups[FLOOR]+groups[RIM]:
        v,faces=mesh[i]
        if v[:,2].max()<130 or v[:,2].min()>137 or v[:,1].max()<4.4 or v[:,1].min()>9.:
            continue
        if (v[:,0]*side).max()<=0:
            continue
        tris.append(v[faces])
        color.extend([[245,0,0] if i in old else [99,108,115]]*len(faces))
    dirs=np.array([[side,0.,0.],[side*.87,.07,-.48],[side*.4,-.5,.76],[side*.92,.10,.40]])
    result=[]
    for j,v in enumerate(dirs):
        pic=raster(np.concatenate(tris),np.array(color),port,v,[0.,0.,-side],(490,390),168.)
        rgb=np.asarray(pic)
        arc=np.asarray(raster(cap,np.tile([245,0,0],(24,1)),port,v,[0.,0.,-side],(490,390),168.))
        seen=(rgb[:,:,0]>145)&(rgb[:,:,1]<24)
        disc=(arc[:,:,0]>145)&(arc[:,:,1]<24)
        widened=disc.copy()
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1),(2,0),(-2,0),(0,2),(0,-2)):
            widened|=np.roll(disc,(dx,dy),axis=(0,1))
        exposed=seen&~widened
        result.append(int(exposed.sum()))
        print(side,j,int(seen.sum()),int(exposed.sum()))
        if side==1:
            pic.save(HERE/f"pipe_check_{j}.png")
    return result

if __name__=="__main__":
    for p in (INPUT,CANDIDATE):
        _,ids,g,m=read_full(p)
        print(p.name)
        plan=json.loads((HERE/"build.json").read_bytes())
        visible(m,ids,g,V13["openings"][0],1.,None if p==INPUT else plan["bow"][0]["liner"])

