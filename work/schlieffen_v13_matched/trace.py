from base import *
from edit import unit
from check import face_distance
from common import RING_GEOMETRY

s=json.loads((HERE/"build.json").read_bytes())
_,p,g,m=read_full(CANDIDATE)
for op in s["openings"][:1]:
    a,b=np.array(op["axis"])
    u=unit(b-a); x=unit(np.array([1.,0.,0.])-u*u[0]); y=np.cross(u,x)
    print("axis",a,b,u)
    nearby={i:v[f] for i,(v,f) in m.items() if (v.max(0)>=np.minimum(a,b)-2).all() and (v.min(0)<=np.maximum(a,b)+2).all()}
    stock=np.load(RING_GEOMETRY)["v1148"][:,[0,2]]
    bounds=[]
    for rad in (.5,.45):
        q=np.unique(stock[abs(np.linalg.norm(stock,axis=1)-rad)<.000005].round(5),axis=0)
        bounds.append(q[np.argsort(np.arctan2(q[:,1],q[:,0]))])
    for i,loop in op["joints"]:
        q=np.array(loop)
        t=np.linspace(0.,1.,9,endpoint=False)
        pos=(q[:,None,:]*(1.-t[None,:,None])+np.roll(q,-1,axis=0)[:,None,:]*t[None,:,None]).reshape(-1,3)
        v=(pos-rvec(p[i],"position"))@ng.rotation(p[i].find("rotation"))/rvec(p[i],"scale")
        d=np.minimum(face_distance(bounds[0],v[:,[0,2]]),-face_distance(bounds[1],v[:,[0,2]]))
        print(i,s["new"].get(str(i)),d.min(),abs(v[:,1]).max())
    for angle in np.linspace(0,2*np.pi,12,endpoint=False):
        origin=a-u*.4+.09*(x*np.cos(angle)+y*np.sin(angle))
        hits=[]
        for i,d in nearby.items():
            t=ng.ray_hits(origin,u,d)
            if len(t):
                hits.append((t.min(),i))
        hits=sorted(hits)
        if hits:
            t,i=hits[0]
            print(round(angle,2),round(t,4),i,s["new"].get(str(i)),(origin+t*u).round(3))

