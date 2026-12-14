import numpy as np

from core import section
from details import Surface
from traces import Strokes, TRIM
from waterline import RAIL, RUNS, sample_line, surface_profile


def waterline(ship,hull,y,aft):
    levels=[y-.028,y+.028]
    shapes=[surface_profile(hull,level) for level in levels]
    end=min(s[1].max() for s in shapes)-.003
    knots=np.unique(np.round(np.concatenate([s[1] for s in shapes]),6))
    zs=np.r_[aft,knots[(knots>aft+.00002)&(knots<end-.00002)],end]
    widths=np.array([[fn(z) for fn,_ in shapes] for z in zs])
    nodes=[0,len(zs)-1]
    while True:
        worst=(.0038,0)
        for a,b in zip(nodes,nodes[1:]):
            if b<=a+1: continue
            t=(zs[a+1:b]-zs[a])/(zs[b]-zs[a])
            line=(1-t[:,None])*widths[a]+t[:,None]*widths[b]
            err=np.abs(line-widths[a+1:b]).max(1)
            j=err.argmax()
            worst=max(worst,(float(err[j]),a+1+j))
        if not worst[1]: break
        nodes.append(worst[1])
        nodes.sort()
    def edge(i,sign):
        return np.array([[sign*(w+offset),level,zs[i]+(offset*.85 if i==len(zs)-1 else 0.)]
                         for level,w in zip(levels,widths[i]) for offset in (-.007,.008)])
    for a,b in zip(nodes,nodes[1:]):
        for side in (-1,1):
            ship.vertices('White waterline',edge(b,side),edge(a,side),'C6C3B9',physical=False)
    left=edge(nodes[-1],-1).reshape(2,2,3)
    right=edge(nodes[-1],1).reshape(2,2,3)
    cap=[left]
    for fraction in np.arange(1,8)/8:
        row=[]
        for level,w in zip(levels,widths[-1]):
            x=(2*fraction-1)*w
            cut=section(hull,1,level,[0,2])
            a,b=cut[:,0],cut[:,1]
            use=(a[:,0]<x)!=(b[:,0]<x)
            a,b=a[use],b[use]
            z=(a[:,1]+(x-a[:,0])/(b[:,0]-a[:,0])*(b[:,1]-a[:,1])).max()
            row.append([[x,level,z-.010],[x,level,z+.008]])
        cap.append(np.asarray(row))
    cap.append(right)
    for a,b in zip(cap,cap[1:]):
        vertices=np.r_[a,b]
        ship.vertices('White waterline',vertices[:,1],vertices[:,0],'C6C3B9',physical=False)
    return {'elevation_m':y,'width_m':.056,'span_z_m':[aft,float(np.max(np.array(cap)[...,2]))],
            'maximum_chord_error_m':worst[0]}


def rails_for(tex,lo,hi):
    x=np.arange(lo,hi+1)
    guide=np.interp(x,*RAIL.T)
    image=tex.image.min(2)
    offsets=np.arange(-6,11)
    py=np.rint(guide).astype(int)[:,None]+offsets
    scores=np.mean([image[py,x[:,None]+i] for i in (-4,-2,0,2,4)],axis=0)
    options=np.array([(a,b) for a in range(len(offsets)) for b in range(a+4,min(a+8,len(offsets)))])
    fit=scores[:,options[:,0]]+scores[:,options[:,1]]
    fit-=.65*abs(offsets[options[:,0]])+.25*abs(offsets[options[:,1]]-5)
    best=options[fit.argmax(1)]
    drawn=py[np.arange(len(x))[:,None],best].astype(float)+.5
    # Suppress pixel quantization and intersections with the diagonal strokes.
    smoothed=[]
    for row in drawn.T:
        kernel=np.ones(19)/19
        smoothed.append(np.convolve(np.pad(row,9,mode='edge'),kernel,mode='valid'))
    rail=np.stack(smoothed,axis=1)
    y=np.floor(rail.mean(1)).astype(int)
    mask=image[y,x]>100
    begins=np.flatnonzero(mask&~np.r_[False,mask[:-1]])
    ends=np.flatnonzero(mask&~np.r_[mask[1:],False])
    centers=np.array([(x[m]+x[n])/2 for m,n in zip(begins,ends) if n-m<9])
    steps=np.diff(centers)
    valid=steps[(steps>=8)&(steps<23)]
    pitch=float(np.median(valid)) if len(valid) else 13.
    return x,rail,centers,pitch


def projected(tex,x,y,sign):
    v=y if sign<0 else 1311.5-y
    p=tex.map((x,v))
    if p is None:
        raise ValueError(f'No walkway map at {(x,v)}')
    return p[0][[1,2]]


def line_edges(ship,tex,hull):
    sides={s:Strokes(ship,Surface(hull,0,s)) for s in (-1,1)}
    rails=[]
    diagonals=[]
    pitches=[]
    for lo,hi in RUNS:
        # Use the first clear pixels after each intentionally open end.
        lo,hi=lo+3,hi-3
        x,ry,c,pitch=rails_for(tex,lo,hi)
        pitches.append(pitch)
        knot=np.r_[np.arange(lo,hi,176),hi]
        for side,strokes in sides.items():
            for j in (0,1):
                guide=[projected(tex,q,np.interp(q,x,ry[:,j]),side) for q in knot]
                rails+=strokes.path('Walkway borders',guide,.024,TRIM,relief=.023,error=.024)
            a=projected(tex,lo,ry[0,0],side)
            b=projected(tex,lo,ry[0,1],side)
            rails+=strokes.path('Walkway borders',[a,b],.024,TRIM,relief=.023,error=.024)
            # Follow the phase observed in the light pixels along the middleway.
            usable=c[(c>=lo+6)&(c<=hi-6)]
            selected=[]
            for q in usable:
                if not selected or q-selected[-1]>=pitch*.83:
                    selected.append(q)
            # Prefer even spacing across a complete run within the stock-piece limit.
            count=max(2,round(len(selected)*.49))
            for q in np.interp(np.linspace(0,len(selected)-1,count),
                               np.arange(len(selected)),selected):
                da,db=q+pitch*.35,q-pitch*.35
                a=projected(tex,da,np.interp(da,x,ry[:,0]),side)
                b=projected(tex,db,np.interp(db,x,ry[:,1]),side)
                diagonals+=strokes.path('Walkway diagonals',[a,b],.019,TRIM,
                                         relief=.023,error=.024)
                # The hatch has the same texture direction on both sides.
    return {'walkway_rail_parts':len(rails),'diagonal_parts':len(diagonals),
            'diagonal_detected_pitch_px':pitches}


def build(ship,tex,hull):
    level,aft,n=sample_line(tex)
    stripe=waterline(ship,hull,level,aft)
    return {**stripe,**line_edges(ship,tex,hull),'atlas_waterline_samples':n}
