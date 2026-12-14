from functools import lru_cache

import numpy as np

from core import HERE, PUMP, RadialBody, section, world


class Surface:
    def __init__(self, triangles, depth=1, sign=1):
        self.tris = np.asarray(triangles)
        self.depth = depth
        self.sign = sign
        self.side = 1-depth
        self.lo = self.tris[:, :, 2].min(1)
        self.hi = self.tris[:, :, 2].max(1)

    @lru_cache(maxsize=2048)
    def cut(self, z):
        return section(self.tris[(self.lo < z) & (self.hi >= z)], 2, z, [self.side, self.depth])

    def outward(self, z, side, default=None):
        segments = self.cut(float(z))
        a, b = segments[:, 0], segments[:, 1]
        valid = (a[:,0] < side) != (b[:,0] < side)
        a, b = a[valid], b[valid]
        if not len(a):
            return default
        t = (side-a[:,0])/(b[:,0]-a[:,0])
        return float(np.max(self.sign*(a[:,1]+t*(b[:,1]-a[:,1]))))

    def xyz(self, z, u, v):
        p = [None, None, z]
        p[self.side] = u
        p[self.depth] = self.sign*v
        return np.array(p)


def stations(lo, hi, count):
    t = .5*(1-np.cos(np.linspace(0,np.pi,count)))
    return lo+(hi-lo)*t


def enclosed_radial(ship, group, tris, center, count, fractions, color):
    mean = tris.mean((0,1))[:2] - center
    radial = mean/np.linalg.norm(mean)
    tangent = np.array([-radial[1],radial[0]])
    frame = np.stack([radial,tangent],axis=1)
    local = tris.copy()
    local[:,:,:2] = (local[:,:,:2]-center)@frame
    surf = Surface(local)
    lo,hi = surf.lo.min(),surf.hi.max()
    rings = []
    for z in stations(lo+.004,hi-.004,count):
        cut = surf.cut(float(z))
        u0,u1 = cut[:,:,0].min(),cut[:,:,0].max()
        us = u0+.001 + (u1-u0-.002)*np.array(fractions)
        sections = []
        for u in us:
            upper = surf.outward(z,u)
            a, b = cut[:,0], cut[:,1]
            hit = (a[:,0]<u)!=(b[:,0]<u)
            a,b = a[hit],b[hit]
            t = (u-a[:,0])/(b[:,0]-a[:,0])
            sides = a[:,1]+t*(b[:,1]-a[:,1])
            lower = sides.min()
            c = (upper+lower)/2
            half = max(.0015,(upper-lower)/2)
            sections.append([np.r_[np.array([u,c+sgn*half])@frame.T+center,z] for sgn in (-1,1)])
        rings.append(sections)
    for a,b in zip(rings,rings[1:]):
        for i in range(len(fractions)-1):
            ship.vertices(group,[*b[i],*b[i+1]],[*a[i],*a[i+1]],color,physical=False)


def plate(ship, group, tris, host, count, fractions, color, edge=None, seat=.022):
    src = Surface(tris, host.depth, host.sign)
    lo,hi = src.lo.min(),src.hi.max()
    if hi-lo < .006:
        raise ValueError(f'Cannot loft {group} at {lo}')
    margin = min(.006,(hi-lo)*.015)
    rings = []
    for z in stations(lo+margin,hi-margin,count):
        cut = src.cut(float(z))
        cmin,cmax = cut[:,:,0].min(),cut[:,:,0].max()
        inset = min(.002,(cmax-cmin)*.04)
        us = cmin+inset+(cmax-cmin-2*inset)*np.asarray(fractions)
        ring = []
        for u in us:
            outside = src.outward(z,u)
            if outside is None:
                near = cut.reshape(-1,2)
                outside = host.sign*near[np.argmin(abs(near[:,0]-u)),1]
            ref = host.outward(z,u,outside-.04)
            upper = max(outside,ref+seat)
            lower = ref-.018
            ring.append([host.xyz(z,u,lower),host.xyz(z,u,upper)])
        rings.append(np.array(ring))
    for k,(aft,fore) in enumerate(zip(rings,rings[1:])):
        for j in range(len(fractions)-1):
            tint = edge if edge and (k in (0,len(rings)-2) or j in (0,len(fractions)-2)) else color
            ship.vertices(group, [*fore[j],*fore[j+1]], [*aft[j],*aft[j+1]], tint)


def pump(ship, src):
    shell = src.components('Hull')[1]
    ctr_y = .15024
    lo, hi = shell[:,:,2].min(), shell[:,:,2].max()
    def rim(z):
        p = section(shell,2,z,[0,1]).reshape(-1,2)-[0,ctr_y]
        rr = np.linalg.norm(p,axis=1)
        inner, outer = rr.min(),rr.max()
        return (min(inner,outer-.018),outer,z)

    center, length, radius = -80.79,1.70,3.177
    pipe_from, pipe_to = center-length/2,center+length/2
    ship.stock('Pump-jet shroud',1148,[0,ctr_y,center],[90,0,0],
               [2*radius,length,2*radius],PUMP,physical=False)
    stock = np.load(HERE/'stock.npz')['1148_v']
    actual = world(ship.ship.findall('part')[-1],stock)
    near = actual[np.isclose(actual[:,2],pipe_from,atol=1e-6,rtol=0)]
    xy = near[:,:2]-[0,ctr_y]
    distance = np.linalg.norm(xy,axis=1)
    outer = np.unique(np.round(xy[distance>radius-.01],8),axis=0)
    outer = outer[np.argsort(np.arctan2(outer[:,1],outer[:,0]))]
    dirs = outer/np.linalg.norm(outer,axis=1)[:,None]
    assert len(dirs)==24
    ends = [(lo+.010,-83.10,pipe_from),(pipe_to,-79.31,hi-.010)]
    for path in ends:
        profiles = [(radius*.9,radius,z) if z in (pipe_from,pipe_to) else rim(z) for z in path]
        for (ri,ro,z0),(fi,fo,z1) in zip(profiles,profiles[1:]):
            def edge(z,j,k,outer,inner):
                return [np.r_[dirs[ii]*r+[0,ctr_y],z] for r in (outer,inner) for ii in (j,k)]
            for j in range(len(dirs)):
                k = (j+1)%len(dirs)
                ship.vertices('Pump-jet shroud',edge(z1,j,k,fo,fi),edge(z0,j,k,ro,ri),PUMP)

    # The stock annulus and straight pipe line the thicker portion of the
    # housing. Their transformed mesh remains inside the exterior.
    ship.stock('Pump-jet shroud', 717, [0,ctr_y,-83.53], [90,0,0],
               [5.78,1.55,5.78], '24272A', physical=False)
    ship.stock('Pump-jet shroud',1148,[0,ctr_y,-80.79],[90,0,0],
               [6.04,1.52,6.04],'242729',physical=False)

    src_hub = RadialBody(src.components('Propeller')[0], 20, 'hub')
    cuts = [src_hub.lo+.001,-84.63,-84.04,-83.28,-82.56,src_hub.hi-.002]
    def axis(z):
        points,_ = src_hub.ring(z)
        r = np.linalg.norm(points[:,:2]-[0,ctr_y],axis=1).mean()
        return [0,ctr_y,z],r
    for a,b in zip(cuts,cuts[1:]):
        p,ra = axis(a)
        q,rb = axis(b)
        ship.circular('Pump-jet hub',p,ra,q,rb,'967030',physical=False)
    for i in range(44,53):
        enclosed_radial(ship,'Pump-jet static details',src.components('Hull')[i],
                        [0,ctr_y],3,[0,.5,1], '333638')
    for vane in src.components('Propeller')[1:10]:
        enclosed_radial(ship,'Pump-jet static details',vane,[0,ctr_y],3,
                         [0,.5,1],'967030')
    return {'tube_range_z_m':[pipe_from,pipe_to],'axis_y_m':ctr_y,
            'tube_outer_radius_m':radius,'end_stations_m':ends}


def fittings(ship, src, hull, sail, *, submerged=False):
    deck = Surface(hull)
    crown = Surface(sail)
    components = src.components('Hull')
    for name in src.objects:
        if name.startswith('VLS_Door_'):
            plate(ship, 'Deck hatches', src.components(name)[0], deck, 5 if submerged else 6,
                  [0,.039,.5,.961,1], '303437', '202427', seat=.025)
        elif name.startswith('Hatch_'):
            plate(ship,'Sail fittings',src.whole(name),crown,4,[0,.15,.85,1],
                  '353A3C','25282B',seat=.017)
    if not submerged:
        for name in ('Fwd_Door_Port','Fwd_Door_Starboard'):
            sign = -1 if name.endswith('Port') else 1
            plate(ship,'Bow fairings',src.whole(name),Surface(hull,0,sign),
                  7,[0,.09,.5,.91,1],'2E3235','222628',seat=.016)
    for k in range(1,7):
        plate(ship,'Bow fairings',src.whole(f'Tube_{k}'),deck,6,[0,.1,.5,.9,1],
              '2D3234','222628',seat=.017)

    for i,sign in [(2,-1),(3,1)]:
        plate(ship,'Hull fittings',components[i],Surface(hull,0,sign),14,
              [0,.27,.73,1],'262B2F',seat=.016)
    for i in (37,38,39,42,54,55,56,57,58,59,61,63):
        t = components[i]
        a = t.mean((0,1))
        surf = deck if a[1] > 3.5 else Surface(hull,0,np.sign(a[0]))
        plate(ship,'Hull fittings',t,surf,4,[0,.15,.85,1],
              '272C2F' if a[1]<0 else '2D3134','212527',seat=.018)
    for i in (35,36,40,41,43,53,64,65,83,88):
        t = components[i]
        plate(ship,'Sail fittings',t,Surface(sail,0,np.sign(t[:,:,0].mean())),
              3,[0,.3,.72,1],'333739','262B2E',seat=.019)
    if submerged:
        for housing in src.components('Sail_Submerged')[1:]:
            plate(ship,'Sail fittings',housing,crown,3,[0,.5,1],
                  '323639',seat=.013)
    else:
        housing = src.components('Sail_Surfaced')[2]
        plate(ship, 'Sail fittings', housing,crown,7,[0,.15,.5,.85,1],
              '323639','282C30',seat=.024)
