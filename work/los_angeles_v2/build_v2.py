from collections import defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent/'los_angeles_20261128'
sys.path.insert(0, str(PREVIOUS))
from build import Ship, Source, round_color, mesh, F, volume
from study import SCALE, components, indices
from sections import section, crossing

OUT = HERE.parents[1]/'outputs'/'Los_Angeles_I_V2'
BASELINE = OUT.parent/'Los_Angeles_I'/'Los_Angeles_I.na'
WATER_HEIGHTS = np.array([-.25, -.15, -.08, -.03, .03, .08, .15, .25])
BODY_BANDS = 8


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def xy_quad(lo, hi, z):
    xlo,ylo,xhi,yhi = lo[0],lo[1],hi[0],hi[1]
    return [[xhi,yhi,z],[xlo,yhi,z],[xhi,ylo,z],[xlo,ylo,z]]


def hull_quad(a, b, z):
    return [[b[0],b[1],z],[-b[0],b[1],z],[a[0],a[1],z],[-a[0],a[1],z]]


class SolidHull:
    def __init__(self, src):
        self.src = src
        zs = np.unique(np.r_[np.linspace(src.zmin,src.zmax,505),src.hull[:,:,2].ravel()])
        zs = zs[np.r_[True,np.diff(zs)>.001]]
        self.sample_z = np.unique(np.r_[zs,src.zmax,54.025,54.045])
        profiles = np.array([self.profile(float(z)) for z in self.sample_z])
        stations = [0,len(profiles)-1]
        while len(stations)<40:
            worst = (-1,0)
            for a,b in zip(stations,stations[1:]):
                if b<=a+1:
                    continue
                u = (self.sample_z[a+1:b]-self.sample_z[a])/(self.sample_z[b]-self.sample_z[a])
                refit = profiles[a]+u[:,None,None]*(profiles[b]-profiles[a])
                errors = np.linalg.norm(refit-profiles[a+1:b],axis=2).max(axis=1)
                eligible = np.minimum(self.sample_z[a+1:b]-self.sample_z[a],
                                      self.sample_z[b]-self.sample_z[a+1:b])>=.023
                errors = np.where(eligible,errors,-1)
                j = int(errors.argmax())
                worst = max(worst,(errors[j],a+1+j))
            if worst[0] < .017:
                break
            stations = sorted([*stations,worst[1]])
        self.z = self.sample_z[stations]
        self.rings = profiles[stations]
        self.sample_points = profiles
        colors = np.load(PREVIOUS/'source_hull_colors.npy')
        roi = colors[(abs(colors[:,0])>2)&(colors[:,2]>-42)&(colors[:,2]<32)]
        self.palette = []
        for lo,hi in zip(WATER_HEIGHTS,WATER_HEIGHTS[1:]):
            mask = (roi[:,1]>=lo)&(roi[:,1]<hi)
            self.palette.append(round_color(np.median(roi[mask,3:6],axis=0)))

    @lru_cache(None)
    def profile(self, z):
        outer = self.src.ring(z)[0]
        side = outer[[*range(24,32),*range(9)],:2]
        side = side[np.argsort(side[:,1])]
        lo,hi = side[0,1],side[-1,1]
        span = hi-lo
        lower = np.clip(WATER_HEIGHTS[0],lo+.018*span,hi-.07*span)
        upper = np.clip(WATER_HEIGHTS[-1],lower+.024*span,hi-.018*span)
        levels = np.interp(WATER_HEIGHTS,WATER_HEIGHTS[[0,-1]],[lower,upper])
        # Compress the transition at the nose while retaining its cross-section order.
        if lo < WATER_HEIGHTS[0] and hi > WATER_HEIGHTS[-1]:
            low_profile = np.r_[side[:8,1],0]
            high_profile = side[8:,1]
            below = np.interp(low_profile, [lo,0], [lo,lower])
            above = np.interp(high_profile,[0,hi],[upper,hi])
        else:
            t = 1-np.cos(np.linspace(0,np.pi/2,BODY_BANDS+1))
            below = lo+t*(lower-lo)
            above = hi-t[::-1]*(hi-upper)
        y = np.r_[below[:-1],levels,above[1:]]
        halfwidth = np.interp(y,side[:,1],side[:,0])
        # Short keel/crown flats retain eight distinct vertices on each hexahedron.
        halfwidth = np.maximum(halfwidth,min(.009,.03*side[:,0].max()))
        return np.c_[halfwidth,y]

    def interpolated(self, z):
        i = int(np.clip(self.z.searchsorted(z)-1,0,len(self.z)-2))
        u = np.clip((z-self.z[i])/(self.z[i+1]-self.z[i]),0,1)
        return self.rings[i]+u*(self.rings[i+1]-self.rings[i])

    def roof(self,z,x):
        profile = self.interpolated(z)
        y = crossing(profile[np.c_[np.arange(len(profile)-1),np.arange(1,len(profile))]],0,abs(x))
        if not len(y):
            return profile[-1,1] if abs(x) <= profile[-1,0] else profile[np.argmax(profile[:,0]),1]
        return float(max(y))

    def side(self,z,y):
        a = self.interpolated(z)
        return float(np.interp(y,a[:,1],a[:,0]))

    def build(self, ship):
        for z0,z1,a,b in zip(self.z,self.z[1:],self.rings,self.rings[1:]):
            for j in range(len(a)-1):
                if j<BODY_BANDS:
                    color, group = self.src.red, 'Hull underwater'
                elif j>=BODY_BANDS+len(self.palette):
                    color, group = self.src.black, 'Hull topside'
                else:
                    color, group = self.palette[j-BODY_BANDS], 'Waterline transition'
                if min(a[j,1],b[j,1]) > .16 and z0 > 53.9:
                    color = self.src.black
                ship.part(group,hull_quad(b[j],b[j+1],z1),hull_quad(a[j],a[j+1],z0),color)


def get_profiles(tri, axis, positions):
    lo,hi = tri[:,:,axis].min(),tri[:,:,axis].max()
    return [section(tri,axis,float(np.clip(p,lo+.001,hi-.001)),(2,1-axis))
            for p in positions]


def section_bounds(profile):
    points = profile.reshape(-1,2)
    return points[:,0].min(),points[:,0].max()


def thickness(profile, z, zmin, zmax, minimum):
    sample = float(np.clip(z,zmin+min(.00005,(zmax-zmin)/4),zmax-min(.00005,(zmax-zmin)/4)))
    values = crossing(profile,0,sample)
    if len(values):
        lower,upper = min(values),max(values)
        center = (lower+upper)/2
        half = max(minimum,(upper-lower)/2)
    else:
        p = profile.reshape(-1,2)
        center = p[np.argmin(abs(p[:,0]-sample)),1]
        half = minimum
    return center-half,center+half


def foil_profiles(tris, axis, spans, chords, *, align=False, clip=None):
    low,high = [(a[:,:,axis].min(),a[:,:,axis].max()) for a in tris][0]
    profiles = []
    for tri in tris:
        a,b = tri[:,:,axis].min(),tri[:,:,axis].max()
        # Align both sources at equal relative span so matched tips stay paired.
        query = a+(np.asarray(spans)-low)/(high-low)*(b-a)
        profiles.append(get_profiles(tri,axis,query))
    results = []
    for offset,position in enumerate(spans):
        arrays = [p[offset] for p in profiles]
        limits = np.array([section_bounds(a) for a in arrays])
        aft,fore = limits.mean(axis=0)
        if clip:
            aft,fore = clip(float(position),float(aft),float(fore))
        chord_z = np.asarray(chords)*(fore-aft)+aft
        out = np.empty((len(chord_z),2,3))
        out[:,:,axis],out[:,:,2] = position,chord_z[:,None]
        for j,z in enumerate(chord_z):
            d = np.array([thickness(p,z,a,b,.006) for p,(a,b) in zip(arrays,limits)])
            t = d.mean(axis=0)
            if align:
                half = (t[1]-t[0])/2
                t = [-half,half]
            out[j,:,1-axis] = t
        results.append(out)
    return np.array(results)


def make_foil(ship, group, plates, color, mirror=None):
    transpose = [0,2,1,3,4,6,5,7]
    reflected = [-1,1,1]
    for a,b in zip(plates,plates[1:]):
        for j in range(len(a)-1):
            front = [a[j+1,0],a[j+1,1],b[j+1,0],b[j+1,1]]
            back = [a[j,0],a[j,1],b[j,0],b[j,1]]
            ship.part(group,front,back,color,physics=False)
            if mirror is not None:
                mirror[0].append(len(ship.ship))
                # This transposition reverses winding while retaining the
                # diamond orientation of all six native face triangulations.
                opposite = ship.seams[-1][transpose]*reflected
                ship.part(group,opposite[:4],opposite[4:],color,physics=False)
                mirror[1].append(len(ship.ship))


def centered_foil(ship, group, tri, color, positions, chords, embed):
    lo,hi = tri[:,:,1].min(),tri[:,:,1].max()
    ys = np.unique(np.r_[lo,positions,hi])
    ys = ys[(ys>=lo)&(ys<=hi)]
    plates = foil_profiles([tri],1,ys,chords,align=True)
    if embed < 0:
        plates[0,:, :,1] += embed
    else:
        plates[-1,:, :,1] += embed
    make_foil(ship,group,plates,color)


def positive_pair(components):
    return sorted([a*np.array([np.sign(a[:,:,0].mean()),1,1]) for a in components],
                  key=lambda a: a[:,:,0].max(),reverse=True)


def stern_controls(ship, src, pairs):
    fixed = positive_pair(src.groups['5'][2:4])
    moving = positive_pair(src.groups['sternplanes_9'])
    lo,hi = fixed[0][:,:,0].min(),fixed[0][:,:,0].max()
    tip = float(np.mean([t[:,:,0].max() for t in moving]))
    horn_start = tip+.009
    hinge = -49.591
    tab_x = [5.092,5.498]
    fixed_spans = [lo,1.95,2.62,4.10,*tab_x,horn_start,hi]
    plates = foil_profiles(fixed,0,fixed_spans,[0,.09,.27,.53,.78,1],
                           clip=lambda x,a,b: (hinge,max(b,hinge+.06)))
    plates[0,:,:,0] -= .4
    fixed_pairs = pairs.setdefault('stern_fixed',[[],[]])
    make_foil(ship,'Fixed planes',plates,src.black,fixed_pairs)

    # Estimate a continuous outer skin from intact sections on both sides.
    # The step in the hinge is introduced by the planform, with a true narrow
    # clearance; sampling disconnected notch sections would generate triangles
    # spanning the cutout.
    references = [2.75,5.80]
    regular = [[section(t,0,x,(2,1)) for t in moving] for x in references]

    def airfoil_sheet(xs, zs_at):
        profiles = []
        for x in xs:
            u = np.clip((x-references[0])/(references[1]-references[0]),-.35,1.16)
            points = []
            for z in zs_at(x):
                ranges = [np.mean([thickness(s,z,*section_bounds(s),.006)
                                   for s in station],axis=0) for station in regular]
                y = (1-u)*ranges[0]+u*ranges[1]
                points.append([[x,y[0],z],[x,y[1],z]])
            profiles.append(points)
        return np.array(profiles)

    edge = -50.977
    leaf_front = hinge-.030
    moving_pairs = pairs.setdefault('stern_leaves',[[],[]])
    lo_m = float(np.mean([t[:,:,0].min() for t in moving]))-.13
    leaf_x = [lo_m,1.740,2.092,3.95,5.078,5.505,tip]
    main = airfoil_sheet(leaf_x,lambda x: np.linspace(-52.219,
                           -52.108 if x==lo_m else edge,4))
    make_foil(ship,'Control leaves',main,src.black,moving_pairs)
    for xs in ([1.740,2.092,3.95,5.078],[5.505,tip]):
        lip = airfoil_sheet(xs,lambda x: np.linspace(edge,leaf_front,4))
        make_foil(ship,'Control leaves',lip,src.black,moving_pairs)

    tab = airfoil_sheet(tab_x,lambda x: np.linspace(edge+.026,hinge,4))
    tab[:,-1] = plates[4:6,0]
    make_foil(ship,'Fixed planes',tab,src.black,pairs.setdefault('stern_tabs',[[],[]]))
    horn = foil_profiles(fixed,0,[horn_start,hi],[0,.38,.72,1],
                         clip=lambda x,a,b: (-52.233 if x==horn_start else -52.39,hinge))
    horn[:,-1] = plates[-2:,0]
    make_foil(ship,'Fixed planes',horn,src.black,pairs.setdefault('stern_horns',[[],[]]))


def controls(ship, src):
    g = src.groups
    pairs = {}
    sail = [0,.035,.10,.22,.4,.59,.75,.88,.96,1]
    compact = [0,.08,.23,.44,.66,.86,1]
    foil = [0,.07,.22,.44,.68,.88,1]
    centered_foil(ship,'Sail',g['sail_surfaced_10'][0],src.black,
                  [5.61,6.35,8.20,9.85,10.73,11.16,11.32],sail,-.16)
    centered_foil(ship,'Control leaves',g['rudders_7'][0],src.black,
                  [1.8,2.35,3.5,5.1,6.85],foil,-.24)
    centered_foil(ship,'Control leaves',g['rudders_7'][1],src.red,
                  [-4.92,-3.75,-2.65,-1.76,-1.27],foil,.23)

    ts = positive_pair(g['sailplanes_8'])
    lo,hi = ts[0][:,:,0].min(),ts[0][:,:,0].max()
    plates = foil_profiles(ts,0,[lo,1.55,2.72,3.86,hi],compact)
    plates[0,:,:,0] -= .21
    make_foil(ship,'Control leaves',plates,src.black,pairs.setdefault('sail_planes',[[],[]]))

    stern_controls(ship,src,pairs)
    return pairs


class Details:
    def __init__(self, ship, src, hull):
        self.ship,self.src,self.hull = ship,src,hull
        self.faces = {n:components(src.v,f) for n,f in src.objects.items() if n not in ('prop_6','crew_12')}
        self.log = defaultdict(list)

    def surface(self,name,j):
        return self.src.v[indices(self.faces[name][j])]

    def shade(self,name,j):
        colors = []
        for f in self.faces[name][j]:
            t = self.src.textures[f[3]]
            u,v = self.src.uv[[a[1] for a in f[:3]]].mean(0)
            colors.append(t.getpixel((int((u%1)*t.width),int(((1-v)%1)*t.height))))
        return round_color(np.median(colors,axis=0))

    def record(self, key, start):
        actual = len(self.ship.ship)-start
        if actual:
            self.log[key].append(actual)

    def cap(self, key, group, tri, color, split=2, layers=2, floor=None, embed=.028):
        zmin,zmax = tri[:,:,2].min(),tri[:,:,2].max()
        if zmax-zmin < .013:
            z0 = (zmin+zmax)/2
            lo,hi = tri.min((0,1)),tri.max((0,1))
            return self.box(key,group,lo,hi,color,z_override=(z0-.008,z0+.008))
        start = len(self.ship.ship)
        stations = np.linspace(zmin,zmax,split+1)
        profiles = []
        for z in stations:
            t = np.clip(z,zmin+min(.004,.035*(zmax-zmin)),zmax-min(.004,.035*(zmax-zmin)))
            seg = section(tri,2,float(t),(0,1))
            p = seg.reshape(-1,2)
            min_xy,max_xy = p.min(0),p.max(0)
            low,high = min_xy[1],max_xy[1]
            if floor is not None:
                low = max(low,float(floor))
                if high-low < .01:
                    low = high-.01
            bounds = []
            for y in np.linspace(low,high,layers+1):
                hits = crossing(seg,1,np.clip(y,min_xy[1]+.000001,max_xy[1]-.000001))
                if len(hits):
                    left,right = min(hits),max(hits)
                else:
                    center = p[np.argmin(abs(p[:,1]-y)),0]
                    left,right = center-.009,center+.009
                half = max((right-left)/2,.007)
                center = (left+right)/2
                bounds.append([center-half,center+half,y])
            bounds = np.array(bounds)
            bounds[0,2] -= embed
            profiles.append(bounds)
        for z0,z1,a,b in zip(stations,stations[1:],profiles,profiles[1:]):
            def quad(p,q,z):
                return [[q[1],q[2],z],[q[0],q[2],z],[p[1],p[2],z],[p[0],p[2],z]]
            for j in range(len(a)-1):
                self.ship.part(group,quad(b[j],b[j+1],z1),quad(a[j],a[j+1],z0),color,physics=False)
        self.record(key,start)

    def box(self,key,group,lo,hi,color,z_override=None):
        start = len(self.ship.ship)
        lo,hi = np.asarray(lo).copy(),np.asarray(hi).copy()
        mid = (lo+hi)/2
        half = np.maximum((hi-lo)/2,[.008,.009,.008])
        lo,hi = mid-half,mid+half
        if z_override:
            lo[2],hi[2] = z_override
        self.ship.part(group,xy_quad(lo,hi,hi[2]),xy_quad(lo,hi,lo[2]),color,physics=False)
        self.record(key,start)

    def tile(self,key,name,j,axis,count=2,across=1,proud=.028,embed=.028):
        tri = self.surface(name,j)
        group = 'Deck fittings' if axis==1 else 'Side surface detail'
        shade = self.shade(name,j)
        low,high = tri[:,:,2].min(),tri[:,:,2].max()
        knots = np.linspace(low,high,count+1)
        if high-low>15:
            knots = np.unique(np.r_[knots,self.hull.z[(self.hull.z>low)&(self.hull.z<high)]])
        plates = []
        for z in knots:
            radius = min(.002,(high-low)/15)
            t = np.clip(z,low+radius,high-radius)
            try:
                profile = section(tri,2,float(t),(0,1)).reshape(-1,2)
            except ValueError:
                profile = tri.reshape(-1,3)[:,:2]
            transverse = profile[:,1-axis]
            a,b = transverse.min(),transverse.max()
            if b-a < .012:
                a,b = (a+b)/2-.006,(a+b)/2+.006
            coord = np.linspace(a,b,across+1)
            if axis==1:
                surface = np.array([self.hull.roof(z,x) for x in coord])
                inner = np.c_[coord,surface-embed,np.full_like(coord,z)]
                outer = np.c_[coord,surface+proud,np.full_like(coord,z)]
            else:
                side = np.sign(tri[:,:,0].mean())
                surface = np.array([self.hull.side(z,y) for y in coord])
                inner = np.c_[side*(surface-embed),coord,np.full_like(coord,z)]
                outer = np.c_[side*(surface+proud),coord,np.full_like(coord,z)]
            plates.append(np.stack((outer,inner),axis=1))
        start = len(self.ship.ship)
        for a,b in zip(plates,plates[1:]):
            for j in range(across):
                k = j+1
                self.ship.part(group,[b[j,0],b[k,0],b[j,1],b[k,1]],
                               [a[j,0],a[k,0],a[j,1],a[k,1]],shade,physics=False)
        self.record(key,start)

    def add_all(self):
        for j in [4,*range(10,19)]:
            self.cap(f'hull_{j}','Deck fittings',self.surface('5',j),self.shade('5',j),
                     split=5 if j==4 else 2,layers=4 if j==4 else 2)
        self.tile('deck_long_outer','5',1,1,count=13,across=2,proud=.036,embed=.047)
        self.tile('deck_long_inner','5',7,1,count=9,proud=.027,embed=.03)
        for j in range(23,54):
            self.tile(f'deck_cover_{j}','5',j,1,count=3 if j in (23,24,25,26,29) else 1,
                      proud=.016,embed=.028)
        for name in ('tube1_13','tube2_14','tube3_15','tube4_16'):
            self.tile(name,name,0,0,count=3,proud=.014,embed=.029)
        # Geometry visible near the upper and lower stern roots.
        for j in (19,20,21,22,27,28):
            t = self.surface('5',j)
            self.cap(f'stern_fairing_{j}','Fixed planes',t,self.shade('5',j),
                     split=3 if j in (21,22,27,28) else 2,layers=2,embed=.05)
        for j in (3,4,5,6,7,8,9,11,12):
            t = self.surface('sail_surfaced_10',j)
            self.cap(f'sail_hatch_{j}','Sail fittings',t,self.shade('sail_surfaced_10',j),
                     split=2,layers=2)
        for name,picks in [('periscope_base_0',[0]),('periscope_1',[0,1]),
                           ('radar_mast_2',[0,3,4,5]),('esm_mast_3',[0]),
                           ('masts_4',[0,1,2,3,4])]:
            for j in picks:
                t = self.surface(name,j)
                self.cap(f'{name}_{j}','Sail fittings',t,self.shade(name,j),split=2,
                         layers=2,floor=10.97,embed=.058)
        for j in (2,3,4):
            t = self.surface('rudders_7',j)
            self.cap(f'rudder_top_{j}','Sail fittings',t,self.shade('rudders_7',j),
                     split=2,layers=2,embed=.026)
        for name,j in [('sail_surfaced_10',10),('5',6)]:
            t = self.surface(name,j)
            self.box(f'{name}_staff_{j}','Sail fittings',t.min((0,1)),t.max((0,1)),self.shade(name,j))
        self.flag()

    def flag(self):
        tri = self.surface('animatedflag_11',0)
        lo,hi = tri.min((0,1)),tri.max((0,1))
        x = (lo[0]+hi[0])/2
        ys = np.linspace(lo[1],hi[1],14)
        red,white,blue = '873640','C8C4B6','30405D'
        for j,(y0,y1) in enumerate(zip(ys,ys[1:])):
            shade = white if j%2 else red
            if j < 6:
                self.box('flag','Flag',[x-.008,y0,lo[2]],[x+.008,y1,hi[2]],shade)
            else:
                split = hi[2]-.4*(hi[2]-lo[2])
                self.box('flag','Flag',[x-.008,y0,lo[2]],[x+.008,y1,split],shade)
                self.box('flag','Flag',[x-.008,y0,split],[x+.008,y1,hi[2]],blue)


def main(path):
    src = Source(path)
    hull = SolidHull(src)
    ship = Ship(src)
    ship.ship.set('description','Los Angeles I V2 | Solid hull, OBJ surface details, symmetric control surfaces')
    hull.build(ship)
    hull_count = len(ship.ship)
    pairs = controls(ship,src)
    control_count = len(ship.ship)-hull_count
    detail = Details(ship,src,hull)
    detail.add_all()
    assert len(ship.ship)<=1500
    out = OUT/'Los_Angeles_I_V2.na'
    count = ship.finish(out)
    np.savez(HERE/'v2_design.npz',targets=ship.seams,stations=hull.z,rings=hull.rings,
             sample_z=hull.sample_z,sample_points=hull.sample_points)
    report = dict(baseline_sha256=digest(BASELINE),na_sha256=digest(out),
                  obj_sha256=src.obj_hash,source_zip_sha256=digest(path),scale=SCALE,
                  hull_length_m=src.zmax-src.zmin,count=count,hull_count=hull_count,
                  sail_and_controls_count=control_count,detail_parts=count-hull_count-control_count,
                  waterline_heights_m=WATER_HEIGHTS.tolist(),waterline_colors=hull.palette,
                  groups={k:len(v) for k,v in ship.groups.items()},paired_leaves=pairs,
                  details={k:sum(v) for k,v in detail.log.items()},
                  excluded=['prop_6','crew_12','internal portions of retracted masts'])
    (HERE/'build_v2.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('paired_leaves','details')},indent=2))


if __name__ == '__main__':
    main(Path(sys.argv[1]))
