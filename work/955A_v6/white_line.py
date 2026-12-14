import numpy as np

from core import section
from lattice import TINT
from waterline import sample_line, surface_profile


def front(zcut,x):
    a,b=zcut[:,0],zcut[:,1]
    use=(a[:,0]<x)!=(b[:,0]<x)
    a,b=a[use],b[use]
    return (a[:,1]+(x-a[:,0])*(b[:,1]-a[:,1])/(b[:,0]-a[:,0])).max()


def make(ship,tex,hull):
    y,aft,sample_count=sample_line(tex)
    levels=[y-.028,y+.028]
    shapes=[surface_profile(hull,h) for h in levels]
    end=83.79
    native=np.unique(np.round(np.concatenate([s[1] for s in shapes]),6))
    zs=np.r_[aft,native[(native>aft+.00002)&(native<end-.00002)],end]
    width=np.array([[fn(z) for fn,_ in shapes] for z in zs])
    nodes=[0,len(zs)-1]
    while True:
        worst=(.0072,None)
        for a,b in zip(nodes,nodes[1:]):
            t=(zs[a+1:b]-zs[a])/(zs[b]-zs[a])
            if not len(t):
                continue
            line=(1-t[:,None])*width[a]+t[:,None]*width[b]
            errors=abs(line-width[a+1:b]).max(1)
            inside=(zs[a+1:b]-zs[a]>.22)&(zs[b]-zs[a+1:b]>.22)
            errors[~inside]=0
            i=int(errors.argmax())
            if errors[i]>worst[0]:
                worst=(float(errors[i]),a+1+i)
        if worst[1] is None:
            break
        nodes.append(worst[1])
        nodes.sort()
    def edge(i,sign):
        tilt=.9 if i==nodes[-1] else 0.
        top=.015+.018*np.clip((zs[i]-82.7)/.55,0,1)
        return np.array([[sign*(w+o),h,zs[i]+tilt*o]
                         for h,w in zip(levels,width[i]) for o in (-.019,top)])
    for a,b in zip(nodes,nodes[1:]):
        for s in (-1,1):
            ship.vertices('White waterline',edge(b,s),edge(a,s),TINT,physical=False)
    cuts=[section(hull,1,h,[0,2]) for h in levels]
    caps=[edge(nodes[-1],-1).reshape(2,2,3)]
    for r in [-.91,-.77,-.59,-.40,-.20,0,.20,.40,.59,.77,.91]:
        row=[]
        for h,w,c in zip(levels,width[-1],cuts):
            x=w*r
            z=front(c,x)
            row.append([[x,h,z-.014],[x,h,z+.027]])
        caps.append(np.asarray(row))
    caps.append(edge(nodes[-1],1).reshape(2,2,3))
    for a,b in zip(caps,caps[1:]):
        quad=np.r_[a,b]
        ship.vertices('White waterline',quad[:,1],quad[:,0],TINT,physical=False)
    return {'height_m':y,'texture_samples':sample_count,'coverage_z_m':[aft,float(np.max(np.asarray(caps)[...,2]))],
            'longitudinal_segments':2*(len(nodes)-1),'bow_segments':len(caps)-1,
            'span_lengths_m':np.diff(zs[nodes]).tolist()}
