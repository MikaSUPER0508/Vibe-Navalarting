import numpy as np

from details import Surface
from stripes import projected, rails_for
from traces import Strokes
from waterline import RUNS


TINT='C3C2B8'


def diagonals_for(lo,hi,centers,pitch):
    usable=centers[(centers>=lo+4.6)&(centers<=hi-4.6)]
    out=[float(usable[0])]
    for q in usable[1:]:
        delta=q-out[-1]
        if delta<pitch*.68:
            continue
        n=max(1,int(np.rint(delta/pitch)))
        out.extend(np.linspace(out[-1],q,n+1)[1:])
    while out[0]-pitch>=lo+4.6:
        out.insert(0,out[0]-pitch)
    while out[-1]+pitch<=hi-4.6:
        out.append(out[-1]+pitch)
    return np.array(out)


def smooth_guides(x,ry):
    # Source lengths are original UV pixels. Filter subpixel phase jumps but
    # keep the larger change in the rails on the tapered hull.
    ny=[]
    window=49 if x[0]<110 or x[-1]>3500 else 121
    half=window//2
    for y in ry.T:
        kernel=np.hanning(window)
        kernel/=kernel.sum()
        ny.append(np.convolve(np.pad(y,half,mode='edge'),kernel,mode='valid'))
    return np.stack(ny,axis=1)


def simplify(host,guide,threshold,min_span):
    pts=np.asarray(guide)
    depth=np.array([host.outward(z,y) for y,z in pts])
    pos=np.c_[pts[:,0],depth]
    selected=[0,len(pts)-1]
    while True:
        worst=(threshold,None)
        for a,b in zip(selected,selected[1:]):
            if b<=a+1:
                continue
            t=(pts[a+1:b,1]-pts[a,1])/(pts[b,1]-pts[a,1])
            interp=(1-t[:,None])*pos[a]+t[:,None]*pos[b]
            error=np.linalg.norm(interp-pos[a+1:b],axis=1)
            z=pts[a+1:b,1]
            error[(abs(z-pts[a,1])<min_span)|(abs(z-pts[b,1])<min_span)]=0
            j=error.argmax()
            if error[j]>worst[0]:
                worst=(float(error[j]),a+1+j)
        if worst[1] is None:
            break
        selected.append(worst[1])
        selected.sort()
    return pts[selected]


def support_point(ribbon,z):
    asc=np.argsort(ribbon[:,1])
    return np.array([np.interp(z,ribbon[asc,1],ribbon[asc,0]),z])


def build(ship,tex,hull):
    hosts={s:Surface(hull,0,s) for s in (-1,1)}
    report=[]
    for lo,hi in RUNS:
        x,ry,c,pitch=rails_for(tex,lo,hi)
        ry=smooth_guides(x,ry)
        centers=diagonals_for(lo,hi,c,pitch)
        xs=np.r_[np.arange(lo,hi,12),hi]
        relief=.046 if lo<110 else .040
        for sign,host in hosts.items():
            strokes=Strokes(ship,host)
            lines,bars,ends=[],[],[]
            rails=[]
            for track in (0,1):
                uv=np.interp(xs,x,ry[:,track])
                curve=np.array([projected(tex,q,v,sign) for q,v in zip(xs,uv)])
                ribbon=simplify(host,curve,.025,.80 if lo<110 else 1.80)
                rails.append(ribbon)
                lines.append(strokes.path('Walkway borders',ribbon,.025,TINT,
                                          relief=relief,error=.060))
            for p in (0,-1):
                ends+=strokes.path('Walkway borders',[rails[0][p],rails[1][p]],.023,TINT,
                                   relief=relief,error=.055)
            for q in centers:
                pair=[]
                for track,xp in enumerate((q-pitch*.35,q+pitch*.35)):
                    v=np.interp(xp,x,ry[:,track])
                    _,z=projected(tex,xp,v,sign)
                    pair.append(support_point(rails[track],z))
                bar=strokes.path('Walkway diagonals',pair,.020,TINT,
                                 relief=relief,error=.070)
                assert len(bar)==1
                bars.append(bar[0])
            lengths=np.concatenate([np.abs(np.diff(r[:,1])) for r in rails])
            report.append({'side':sign,'source_px':[lo,hi],'pitch_px':pitch,
                           'rail_ids':lines,'end_ids':ends,'diagonal_ids':bars,
                           'rail_span_lengths_m':lengths.tolist(),'diagonal_uv_centers':centers.tolist()})
    return report
