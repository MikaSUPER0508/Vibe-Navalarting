import numpy as np

from core import section
from details import Surface
from markings import TextureSurface, paint_strip

# Pixel guides distinguish the continuous outer line from the interrupted walkway.
OUTER = np.array([(24,635),(38,542),(50,507),(72,479),(95,458),(120,444),
                  (160,430),(225,420),(350,421),(515,425),(700,424.5),
                  (2890,424.5),(3100,427),(3260,434),(3400,443),
                  (3500,452),(3600,466),(3675,480),(3710,490)],float)
RAIL = np.array([(97,499),(160,459),(225,444),(350,445),(515,447),(700,448),
                 (1100,448),(1750,449),(1998,447),(2321,447),
                 (2720,449),(2980,454),(3105,455),(3260,460),(3400,472),
                 (3500,486),(3600,503),(3675,524),(3717,539)],float)
RUNS = [(99,409),(422,720),(1077,1996),(2320,2966),(3106,3715)]


def white_pixel(texture,x,y):
    img=texture.image
    row=int(round(y))
    ys=np.arange(max(0,row-10),min(img.shape[0],row+11))
    rgb=img[ys,int(x)]
    ok=(rgb.min(1)>=100)&(np.ptp(rgb,axis=1)<32)
    return float(ys[ok][np.argmin(abs(ys[ok]-y))])+.5 if ok.any() else y


def sample_line(texture):
    records=[]
    for x in np.r_[np.arange(40,3694,31),3707]:
        middle=np.interp(x,*OUTER.T)
        for y in (middle,1311-middle):
            m=texture.map([x,white_pixel(texture,x,y)])
            if m is not None:
                records.append([x,*m[0]])
    a=np.asarray(records)
    return float(np.median(a[:,2])),float(np.min(a[a[:,0]>3670,3])),len(a)


def surface_profile(hull,y):
    cut=section(hull,1,y,[2,0])
    aft,fore=cut[:,0],cut[:,1]
    lo,hi=np.minimum(aft[:,0],fore[:,0]),np.maximum(aft[:,0],fore[:,0])

    def width(z):
        use=(lo<=z+1e-5)&(hi>=z-1e-5)&(hi-lo>1e-9)
        a,b=aft[use],fore[use]
        t=np.clip((z-a[:,0])/(b[:,0]-a[:,0]),0,1)
        return np.abs(a[:,1]+t*(b[:,1]-a[:,1])).max()

    return width,cut[...,0].ravel()


def bow_join(ship,hull,levels,widths):
    ends=[]
    for y,w in zip(levels,widths):
        cut=section(hull,1,y,[0,2])
        a,b=cut[:,0],cut[:,1]
        xs=(w+.017)*np.linspace(-1,1,9)
        zs=[]
        for x in xs:
            use=(a[:,0]<x)!=(b[:,0]<x)
            q,r=a[use],b[use]
            z=q[:,1]+(x-q[:,0])/(r[:,0]-q[:,0])*(r[:,1]-q[:,1])
            zs.append(z.max())
        ends.append(np.c_[xs,np.full_like(xs,y),zs])
    levels=np.array(ends)
    for i in range(levels.shape[1]-1):
        quad=levels[:,i:i+2].reshape(-1,3)
        fore=quad+[0,0,.009]
        aft=quad+[0,0,-.012]
        ship.vertices('White waterline',fore,aft,'C6C3B9',physical=False)
    return float(levels[...,2].max())


def draw_waterline(ship,hull,y,aft,bow_covers):
    yy=[y-.028,y+.028]
    host=[surface_profile(hull,level) for level in yy]
    end=min(s[1].max() for s in host)-.003
    shapes=[surface_profile(np.r_[hull,bow_covers],level) for level in yy]
    knots=np.unique(np.round(np.concatenate([s[1] for s in shapes]),6))
    native_nodes=np.r_[aft,knots[(knots>aft+.00002)&(knots<end-.00002)],end]
    points=np.array([[w(z) for w,_ in shapes] for z in native_nodes])
    selected=[0,len(points)-1]
    while True:
        worst=(.0038,0)
        for a,b in zip(selected,selected[1:]):
            if b<=a+1: continue
            q=(native_nodes[a+1:b]-native_nodes[a])/(native_nodes[b]-native_nodes[a])
            linear=(1-q[:,None])*points[a]+q[:,None]*points[b]
            err=np.abs(linear-points[a+1:b]).max(1)
            j=int(err.argmax())
            worst=max(worst,(float(err[j]),a+1+j))
        if worst[1]==0: break
        selected.append(worst[1])
        selected.sort()

    def edge(index,sign):
        return [[sign*(points[index,j]+offset),height,native_nodes[index]]
                for j,height in enumerate(yy) for offset in (-.007,.008)]

    seam=0.
    for a,b in zip(selected,selected[1:]):
        q=(native_nodes[a:b+1]-native_nodes[a])/(native_nodes[b]-native_nodes[a])
        expected=(1-q[:,None])*points[a]+q[:,None]*points[b]
        seam=max(seam,float(np.abs(expected-points[a:b+1]).max()))
        for sign in (-1,1):
            ship.vertices('White waterline',edge(b,sign),edge(a,sign),'C6C3B9',physical=False)
    bow=bow_join(ship,hull,yy,points[-1])
    return {'elevation_m':y,'width_m':yy[1]-yy[0],
            'span_z_m':[aft,bow],'maximum_chord_error_m':seam}


def walkway(ship, texture, hull):
    sides={sign:Surface(hull,0,sign) for sign in (-1,1)}
    stats=[]
    for lo,hi in RUNS:
        for sign in (-1,1):
            host=sides[sign]
            for track in (0,6.7):
                rows=[]
                for x in np.r_[np.arange(lo,hi,83),hi]:
                    primary=float(np.interp(x,*RAIL.T))+track
                    approx=primary if sign<0 else 1311-primary
                    y=white_pixel(texture,x,approx)
                    if abs(y-approx)>2.9:
                        y=approx
                    a,b=[texture.map((x,y+d)) for d in (-.75,.75)]
                    if a is None or b is None or np.sign(a[0][0])!=sign:
                        rows.append(None)
                        continue
                    start,finish=sorted([a[0][1],b[0][1]])
                    if finish-start<.011:
                        start,finish=(start+finish)/2-.0055,(start+finish)/2+.0055
                    rows.append(np.array([(a[0][2]+b[0][2])/2,start,finish]))
                for a,b in zip(rows,rows[1:]):
                    if a is not None and b is not None:
                        paint_strip(ship,'Walkway trim',host,a,b,'A5A79F',stats,4.2)
    return {'walkway_parts':len(stats),'walkway_max_lift_m':max(stats,default=0.)}


def build_marks(ship, src, hull, bow_covers):
    texture=TextureSurface(src)
    line_y,aft,count=sample_line(texture)
    return {**draw_waterline(ship,hull,line_y,aft,bow_covers),**walkway(ship,texture,hull),
            'atlas_waterline_samples':count}
