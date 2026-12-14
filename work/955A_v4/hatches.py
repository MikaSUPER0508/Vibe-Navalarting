import numpy as np

from details import Surface, plate


def hatch_width(source,z):
    p = source.cut(z)[...,0]
    return float(p.min()),float(p.max())


def cover(ship, src, host, name):
    cap = Surface(src.components(name)[0])
    z0,z1 = cap.lo.min()+.004,cap.hi.max()-.004
    zs = np.r_[z0,z0+.056,z0+.43,(z0+z1)/2,z1-.43,z1-.056,z1]
    # Leave the original flat hinge edge while following the rounded inboard nose.
    mirrored = name.startswith('VLS_Door_P')
    rows = []
    for z in zs:
        a,b = hatch_width(cap,z)
        a,b = a+.001,b-.001
        inner = min(.030,(b-a)*.17)
        inset_low,inset_high=a+inner,b-inner
        split=sorted([-3.91,-4.56] if b<0 else [3.91,4.56])
        supports=np.clip(split,[inset_low+.18*(inset_high-inset_low),
                                inset_low+.43*(inset_high-inset_low)],
                               [inset_low+.67*(inset_high-inset_low),
                                inset_low+.91*(inset_high-inset_low)])
        if supports[1]-supports[0]<(inset_high-inset_low)*.07:
            supports=inset_low+(inset_high-inset_low)*np.array([.42,.72])
        xs = [a,inset_low,*supports,inset_high,b]
        row=[]
        for j,x in enumerate(xs):
            top = host.outward(z,x)
            gap = cap.outward(z,x,top)
            lift = min(.100,max(.050,gap-top+.008))
            bevel = .016 if j in (0,len(xs)-1) or z in (zs[0],zs[-1]) else 0.
            row.append([[x,top-.024,z],[x,top+lift-bevel,z]])
        rows.append(row)
    # The source has three small external ears on the D-shaped cover seam.
    ears = []
    for zf,dr,radius in [(0.50,.061,.094),(.145,.062,.086),(.031,.019,.068)]:
        z = z0+zf*(z1-z0)
        a,b = hatch_width(cap,z)
        x = b+dr if mirrored else a-dr
        top = host.outward(z,x)
        iid = ship.circular('Hatch ears', [x,top-.010,z],radius,
                             [x,top+.042,z],radius*.82,'26292B',physical=False)
        ears.append(iid)
    ids=[]
    for k,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(5):
            shade = '1C2022' if j in (0,4) or k in (0,len(rows)-2) else '323637'
            ids.append(ship.vertices('Deck hatches',[*b[j],*b[j+1]],[*a[j],*a[j+1]],shade))
    return {'cover_parts':ids,'ears':ears,'z_m':[float(z0),float(z1)]}


def hatch_set(ship,src,hull):
    top=Surface(hull)
    return {name:cover(ship,src,top,name) for name in src.objects if name.startswith('VLS_Door_')}


def bow_outlines(ship,src,hull):
    host = Surface(hull)
    result = {}
    for name in (n for n in src.objects if n.startswith('Tube_')):
        shape = Surface(src.components(name)[0])
        lo,hi = shape.lo.min()+.006,shape.hi.max()-.006
        zrows = lo+(hi-lo)*np.array([0,.033,.104,.230,.396,.604,.770,.896,.967,1.])
        rows=[]
        for k,z in enumerate(zrows):
            a,b=hatch_width(shape,z)
            inset=min(.015,(b-a)*.06)
            a,b=a+inset,b-inset
            line=min(.039,(b-a)*.23)
            ring=[]
            for j,x in enumerate([a,a+line,b-line,b]):
                contact=host.outward(z,x)
                if contact is None:
                    raise ValueError(f'{name} has no host at {(z,x)}')
                hint=shape.outward(z,x,contact)
                lift=np.clip(hint-contact+.018,.019,.056)
                if j in (0,3) or k in (0,len(zrows)-1):
                    lift=max(.014,lift-.014)
                ring.append([[x,contact-.034,z],[x,contact+lift,z]])
            rows.append(ring)
        ids=[]
        for k,(aft,fore) in enumerate(zip(rows,rows[1:])):
            for band in range(3):
                outline=band in (0,2) or k in (0,len(rows)-2)
                ids.append(ship.vertices('Bow fairings',[*fore[band],*fore[band+1]],
                                         [*aft[band],*aft[band+1]],
                                         '1D2022' if outline else '303537'))
        result[name]=ids
    return result


def refit_sail_fittings(ship,src,sail):
    crown=Surface(sail)
    for name in src.objects:
        if name.startswith('Hatch_'):
            plate(ship,'Sail fittings',src.whole(name),crown,4,[0,.15,.85,1],
                  '353A3C','25282B',seat=.017)
    hull_objects=src.components('Hull')
    for i in (35,36,40,41,43,53,64,65,83,88):
        t=hull_objects[i]
        plate(ship,'Sail fittings',t,Surface(sail,0,np.sign(t[:,:,0].mean())),
              3,[0,.3,.72,1],'333739','262B2E',seat=.019)
    for roof in src.components('Sail_Submerged')[1:]:
        plate(ship,'Sail fittings',roof,crown,3,[0,.5,1],'323639',seat=.013)
