from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

from study import D, F, f32_world, load, normals, np
from build import native, serialize
import orthogonal
from orthogonal import SourceHull, cut
from scipy.interpolate import PchipInterpolator

INPUT = D/'input.na'
CANDIDATE = D/'candidate.na'
SOURCE_OBJ = Path.home()/'Downloads/gw96hull.obj'
BASE_PAINT = ('673E38', '101112', '65727B')
DECK_COLOR = '675B4A'
MIRROR = np.array([-1, 1, 1])


@dataclass
class Panel:
    vertices: np.ndarray
    color: str
    region: str


def frame(outer, inner=None):
    if inner is None:
        inner = outer * MIRROR
    return np.array([outer[1], inner[1], outer[0], inner[0]])


def bands(back, front, region):
    for i in range(len(back)-1):
        y = (front[i,1] + back[i,1])*.5
        paint = BASE_PAINT[0 if y < -1e-6 else 1 if y < .74999 else 2]
        yield Panel(np.r_[frame(front[i:i+2]), frame(back[i:i+2])], paint, region)


def profile(v, z, lo, hi, *, start):
    endpoint, other = (4,0) if start else (0,4)
    match = (abs(v[:,endpoint,2]-z)<1e-4)&((v[:,other,2]-z)*(1 if start else -1)>1e-4)
    points = v[match][:,endpoint:endpoint+4].reshape(-1,3)
    points = points[(points[:,0]>=-1e-6)&(points[:,1]>=lo-1e-5)&(points[:,1]<=hi+1e-5)]
    heights = sorted(set(points[:,1].round(5)))
    return np.array([max(points[abs(points[:,1]-y)<1e-5],key=lambda p:p[0]) for y in heights])


def unique_nodes(points):
    return np.unique(points.round(5),axis=0)


def old_points(v, id_to_index, ids, filt):
    points = v[[id_to_index[i] for i in ids]].reshape(-1,3)
    return unique_nodes(points[filt(points)])


def aft_repair(src, v, ids, colors, id_to_index):
    start = old_points(v,id_to_index,[1617,1618,1720,1721,1728,1729,1750,1752,1755,1921],
                       lambda p:(p[:,0]>0)&(p[:,2]>-75.01)&(p[:,2]<-74.20)&(p[:,1]<1e-5))
    start = np.r_[start,[[8.790304,0.,-74.261375]]]
    start = start[np.argsort(start[:,1])]
    start = np.insert(start, 3, (start[2]+start[3])*.5, axis=0)
    start = np.insert(start, 9, (start[8]+start[9])*.5, axis=0)
    end = profile(v, -50., -7., 0., start=True)
    assert start.shape == end.shape == (13,3), (start,end)
    waterline = old_points(v,id_to_index,[1794,1797,2105,495],
                           lambda p:(p[:,0]>0)&(abs(p[:,1])<1e-5))
    index = np.argsort(waterline[:,2])
    waterline = waterline[index]
    rings = [start]
    lower_knuckles = [(-68.572319, .299, -5.990, -5.435),
                      (-60., .150, -6.630, -6.057)]
    for z, floor_width, skeg_top, bilge in lower_knuckles:
        f = (z-start[-1,2])/(-50-start[-1,2])
        yz = (1-f)*start[:,1:]+f*end[:,1:]
        yz[:,1] += z-yz[-1,1]
        yz[0,0] = src.section(float(yz[0,1]))[1]
        yz[1:3,0] = [skeg_top,bilge]
        x = np.array([src.width(src.section(float(zz))[0],[yy])[0] for yy,zz in yz])
        # Continue the narrow skeg into the round bilge, retaining its floor.
        x[0] = floor_width
        x[1] = max(x[1],x[0]+.001)
        x[-1] = np.interp(z,waterline[:,2],waterline[:,0])
        rings.append(np.c_[x,yz])
    rings.append(end)
    # Joining formers use the same diagonal through the existing skeg end.
    # Thin adjustments to interior points of the old full-width floor are below the bilge.
    panels = [cell for a,b in zip(rings[:2],rings[1:3]) for cell in bands(a,b,'Aft transition')]
    back=rings[-2]
    panels.extend(bands(back[3:],end[3:],'Aft transition'))
    skeg=.30*back[:4]+.70*end[:4]
    skeg[0]=[.15,src.section(float(skeg[0,2]))[1],skeg[0,2]]
    for j,y in [(1,-6.75),(2,-6.56)]:
        z=skeg[j,2]
        skeg[j,:2]=[src.width(src.section(float(z))[0],[y])[0],y]
    panels.extend(bands(back[:4],skeg,'Aft keel taper'))
    panels.extend(bands(skeg,end[:4],'Aft keel taper'))
    zmin,zmax = v[:,:,2].min(1),v[:,:,2].max(1)
    ymax = v[:,:,1].max(1)
    keep_boundary = {1786,1787}
    removed = {i for i,a,b,y,c in zip(ids,zmin,zmax,ymax,colors)
               if a < -50.0001 and b > -74.2611 and y < .00001 and c!='101112' and i not in keep_boundary}
    return panels,removed,rings


def roof_panel(back, front, base_back, base_front, region):
    return Panel(np.array([front[1],front[0],base_front[1],base_front[0],
                           back[1],back[0],base_back[1],base_back[0]]), BASE_PAINT[2], region)


class RedChine:
    def __init__(self, src, v):
        self.src = src
        self.z = np.array([40.,50.,60.,70.])
        self.old = np.array([profile(v,z,2.75,6.55,start=False) for z in self.z])
        self.reference = PchipInterpolator(self.z,
            [[3.4355,4.3943,5.0027],[3.4486,4.411,5.0218],[3.4834,4.4555,5.0724],[3.5468,4.5366,5.1648]],axis=0)
        self.new_end = self.control_ring(70., coarse=True)
        target_z = np.linspace(40.,70.,19)
        self.curves = PchipInterpolator(target_z,np.array([self.control_ring(z)[:,:2] for z in target_z]),axis=0)

    def locked_rails(self,z):
        return [np.interp(z,self.z,self.old[:,i,0]) for i in (0,-1)]

    @staticmethod
    def add_rows(q):
        q = np.insert(q, 1, (q[0]+q[1])*.5, axis=0)
        return np.insert(q, -1, (q[-2]+q[-1])*.45+q[-1]*.10, axis=0)

    def control_ring(self,z,coarse=False):
        # Corrections are shared with the preserved shell at the upper and lower rails.
        edge = self.src.section(z)[0]
        shoulder,blend,crest=self.reference(z)
        if coarse:
            y=np.array([2.75,shoulder,blend,crest,5.30,5.55,5.90,6.55])
        else:
            y=np.array([2.75,shoulder-.32,shoulder,blend,crest,crest+.12,5.52,5.88,6.18,6.55])
        x=self.src.width(edge,y)
        rails=self.locked_rails(z)
        low=np.clip(1.-(y-y[0])/.85,0.,1.)
        high=np.clip(1.-(y[-1]-y)/.95,0.,1.)
        x+=(rails[0]-x[0])*low**2+(rails[1]-x[-1])*high**2
        return np.c_[x,y,np.full(len(y),z)]

    def ring(self,z):
        if z==40.:
            return self.add_rows(self.old[0])
        if z==70.:
            return self.add_rows(self.new_end)
        xy=self.curves(z)
        # Blend from the accepted midships profile into the authored chine.
        for key, span, boundary in [(40.,7.5,self.add_rows(self.old[0])),
                                    (70.,4.,self.add_rows(self.new_end))]:
            t=max(0.,1-abs(z-key)/span)
            t=t*t*(3-2*t)
            if t:
                delta=boundary[:,:2]-self.curves(key)
                xy+=t*delta
        xy[[0,-1],0]=self.locked_rails(z)
        assert np.min(np.diff(xy[:,1]))>.035,xy
        return np.c_[xy,np.full(len(xy),z)]

    def build(self):
        ring=[self.ring(z) for z in np.linspace(40.,70.,13)]
        return [cell for a,b in zip(ring,ring[1:]) for cell in bands(a,b,'Red chine')],ring


class Bow:
    def __init__(self, src, v, chine):
        self.src = src
        self.start = profile(v,70.,-7.,7.25,start=False)
        self.start[15:23] = chine.new_end
        self.stem_base = self.stem(.75)[1]
        self.roof_center = src.vertices[src.vertices[:,2].argmax()]
        self.low_keys = np.array([[70.,self.start[0,1]], [79.72,-6.8003], [87.75,-6.7876],
                                  [92.99,-6.7746],[96.53,-6.7720],[100.00,-6.7760],
                                  [102.3,-6.786], [self.stem_base,-6.795]])
        self.low = PchipInterpolator(*self.low_keys.T)
        self.chine_keys = np.array([[70.,*chine.new_end[1:4,1],5.45],
                                    [79.72,3.65,4.65,5.29,5.44],
                                    [87.75,3.75,4.78,5.43,5.57],
                                    [92.99,3.86,4.90,5.51,5.65],
                                    [96.53,3.96,5.00,5.59,5.73],
                                    [100.0,4.06,5.10,5.68,5.82],
                                    [self.stem_base,4.19,5.23,5.77,5.91]])
        self.chine_y = PchipInterpolator(self.chine_keys[:,0],self.chine_keys[:,1:],axis=0)

    def horizontal(self,y):
        return cut(self.src.tris[:,:,[0,2,1]], y).reshape(-1,2,2)

    def stem(self,y):
        points = self.horizontal(y).reshape(-1,2)
        return points[points[:,1].argmax()]

    def station_z(self,s,y):
        rake = min(1.,(s-70.)/(self.stem_base-70.))
        return s + rake*(self.stem(y)[1]-self.stem_base)

    def width(self,z,y):
        return float(self.src.width(self.src.section(z)[0],[y])[0])

    def hull_ring(self,s):
        if s==70.:
            return self.start.copy()
        y = self.start[:,1].copy()
        y[0] = self.low(s)
        y[1:12] = (y[1:12]/self.start[0,1])*y[0]
        y[1] = max(y[0]+.023,y[1])
        taper = 1-(s-70.)/(self.stem_base-70.)
        old_y = self.start[:,1]
        chine = self.chine_y(s)
        y[16:] = np.interp(old_y[16:],[1.75,*self.chine_keys[0,1:],7.25],
                         [1.75,*chine,7.25])
        y[14] = 1.75+.53*(1-taper)
        y[15] = 2.75+.42*(1-taper)
        points = []
        for i,y0 in enumerate(y):
            z = self.station_z(s,float(y0))
            x = min(.0025,self.width(z-1e-4,y0)) if s==self.stem_base else self.width(z,y0)
            # Keep the first low point on the true centerline forefoot.
            if i==0:
                x = 0. if s<self.stem_base else .0015
            elif s==self.stem_base:
                x = max(.0015,x)
            points.append((x,y0,z))
        return np.array(points)

    def deck_ring(self,s):
        if s==70.:
            return np.array([[0.,8.694041,70.],[4.598979,8.654311,70.],[10.02632,8.415368,70.]])
        if s==self.stem_base:
            tip = self.roof_center.copy()
            # A narrow flat stem permits a forward-facing closing section on each strip.
            return np.array([tip+[0,0,0],tip+[.00085,0,-.0009],tip+[.0017,0,-.0018]])
        weight = (s-70.)/(self.stem_base-70.)
        # Solve the deck intersection in the same slanted former as the side shell.
        z = min(self.src.hi-.00015,s+2.8*weight)
        for _ in range(8):
            deck = self.src.deck(float(z),20.,7.25)
            z = min(self.src.hi-.00015,self.station_z(s,float(deck[1,1])))
        deck = self.src.deck(float(z),20.,7.25)
        return np.c_[deck[[3,2,1]], np.full(3,z)]

    def build(self, extra=0):
        stations = [70.,79.72,87.75,92.99,96.53,100.1,102.,self.stem_base]
        body = [self.hull_ring(s) for s in stations]
        roof = [self.deck_ring(s) for s in stations]
        bases = [np.array([[0.,q[-1,1],q[-1,2]],[d[1,0]*q[-1,0]/max(d[-1,0],1e-9),q[-1,1],q[-1,2]],q[-1]])
                 for d,q in zip(roof,body)]
        panels = []
        for k,(a,b) in enumerate(zip(body,body[1:])):
            panels.extend(bands(a[:16],b[:16],'Bow formers'))
            panels.extend(bands(a[22:],b[22:],'Bow formers'))
            for j in range(2):
                aa,bb = roof[k][j:j+2],roof[k+1][j:j+2]
                ab,ba = bases[k][j:j+2],bases[k+1][j:j+2]
                on = roof_panel(aa,bb,ab,ba,'Bow deck crown')
                panels.extend([on,Panel(on.vertices[[1,0,3,2,5,4,7,6]]*MIRROR,on.color,on.region)])
        return panels+self.fine_chine(stations,body,extra),body,roof

    def fine_chine(self,stations,body,extra):
        bays=[[(s,a[15:23]),(t,b[15:23])]
              for s,t,a,b in zip(stations,stations[1:],body,body[1:])]
        def new_ring(bay,s):
            a,b=bay[0][1],bay[-1][1]
            ratio=(s-bay[0][0])/(bay[-1][0]-bay[0][0])
            q=self.hull_ring(s)[15:23]
            lock=(1-ratio)*a+ratio*b
            q[[0,-1]]=lock[[0,-1]]
            return q
        add,remaining=divmod(extra,7)
        for _ in range(add):
            choices=[]
            for j,bay in enumerate(bays):
                for i,((s,a),(t,b)) in enumerate(zip(bay,bay[1:])):
                    mid=(s+t)*.5
                    fitted=new_ring(bay,mid)
                    diff=fitted-(a+b)*.5
                    error=np.max(np.linalg.norm(diff,axis=1))
                    choices.append((error,j,i,mid,fitted))
            _,j,i,s,q=max(choices,key=lambda item:item[0])
            bays[j].insert(i+1,(s,q))
        plates=[]
        for bay in bays:
            for (_,a),(_,b) in zip(bay,bay[1:]):
                plates.extend(bands(a,b,'Forebody chine'))
        if remaining:
            # Splitting the most twisted panels improves the native face between
            # its existing four crease vertices without moving either edge.
            def warp(panel):
                tri=panel.vertices[F[6:8]]
                n=normals(tri)
                n/=np.linalg.norm(n,axis=1)[:,None]
                return np.linalg.norm(n[0]-n[1])
            split={id(p) for p in sorted(plates,key=warp,reverse=True)[:remaining]}
            refined=[]
            for p in plates:
                if id(p) not in split:
                    refined.append(p)
                    continue
                a,b=p.vertices[[6,4]],p.vertices[[2,0]]
                refined.extend(bands(np.array([a[0],a.mean(0),a[1]]),
                                     np.array([b[0],b.mean(0),b[1]]),'Forebody chine'))
            plates=refined
        return plates


def roof_heights(triangles, points):
    a,b,c=triangles.transpose(1,0,2)
    ab,ac=b-a,c-a
    det=ab[:,0]*ac[:,2]-ab[:,2]*ac[:,0]
    valid=abs(det)>1e-10
    d=points[:,None,[0,2]]-a[None,:,[0,2]]
    safe=np.where(valid,det,1)
    u=(d[:,:,0]*ac[:,2]-d[:,:,1]*ac[:,0])/safe
    t=(ab[:,0]*d[:,:,1]-ab[:,2]*d[:,:,0])/safe
    y=a[:,1]+u*ab[:,1]+t*ac[:,1]
    covered=(u>=-1e-7)&(t>=-1e-7)&(u+t<=1+1e-7)&valid
    return np.where(covered,y,-np.inf).max(1)


def deck_span(a,b, label):
    # Every breadth section is transverse. This gives the board two parallel
    # plan edges and keeps its thickness independent of the side-shell facets.
    af=a-[0.,.24,0.]
    bf=b-[0.,.24,0.]
    return Panel(np.array([b[1],b[0],bf[1],bf[0],a[1],a[0],af[1],af[0]]),DECK_COLOR,label)


def slope_deck_ring(roof,z, margin):
    profile=cut(roof,z).reshape(-1,2)
    if not len(profile):
        profile=cut(roof,z+1e-5).reshape(-1,2)
    w=float(np.max(abs(profile[:,0])))
    rim=w-min(margin,.16*w)
    xs=np.array([-rim,-.48*rim,0.,.48*rim,rim])
    heights=roof_heights(roof,np.c_[xs,np.zeros(len(xs)),np.full(len(xs),z)])
    assert np.isfinite(heights).all(), (z,heights.tolist())
    flat=max(heights[1:4])+.060
    return np.c_[xs[[0,1,3,4]],[heights[0]+.05,flat,flat,heights[-1]+.05],np.full(4,z)]


def deck_runs(rings,label):
    return [deck_span(a[k:k+2],b[k:k+2],label) for a,b in zip(rings,rings[1:]) for k in range(3)]


def decks(v, bow_roof):
    t=v[:,F].reshape(-1,3,3)
    n=normals(t)
    top=t[n[:,1]>.94*np.linalg.norm(n,axis=1)]
    quarter=top[(top[:,:,1].min(1)>=4.94)&(top[:,:,1].max(1)<=5.90)]
    after_main=top[(top[:,:,1].min(1)>=7.77)&(top[:,:,1].max(1)<=8.30)]
    main=top[(top[:,:,1].min(1)>=7.77)&(top[:,:,2].max(1)>=-60.0001)]
    z_main=[*range(-60,71,10),*[float(d[-1,2]) for d in bow_roof[1:-1]],106.87]
    main_ring=[slope_deck_ring(main,z,.24) for z in z_main]
    after_ring=[slope_deck_ring(after_main,z,.24)+[0,.045,0]
                for z in [-76.48,-71.50,-66.69741]]+[main_ring[0]]
    quarter_z=[-101.12,-95.66,-90.21,-84.97,-79.58,-73.70,-67.55]
    quarter_ring=[slope_deck_ring(quarter,z,.24) for z in quarter_z]
    quarter_ring[-2][:,1]+=[.147,.056,.056,.147]
    quarter_ring[-1][:,1]+=[.162,.056,.056,.162]

    def terrace(z, half, y):
        return np.array([[-half,y+.046,z],[half,y+.046,z]])

    lower=[terrace(z,2.86848,9.78745) for z in [-76.34,-68.064]]
    upper=[terrace(z,w,10.98745) for z,w in [(-71.78,2.23),(-70.81,2.86848),(-68.064,2.86848)]]
    caps=[deck_span(a,b,'Aft platform trapezoids')
          for tier in [lower,upper] for a,b in zip(tier,tier[1:])]
    return (deck_runs(main_ring,'Main deck trapezoids')+
            deck_runs(after_ring,'Aft shoulder trapezoids')+
            deck_runs(quarter_ring,'Quarterdeck trapezoids')+caps)


def color_for_original(part,groups):
    i = int(part.get('instanceId'))
    col = part.find('color').get('hex')[:6]
    if col in BASE_PAINT:
        return col
    return BASE_PAINT[0 if i in groups['Underwater hull'] else 2]


def create_na(parts, panels, removed, output):
    doc = ET.parse(INPUT)
    ship = doc.find('ship')
    group_element = ship.find('partGroups')
    groups = {x.get('name'):{int(s) for s in x.get('ids').split(',') if s} for x in group_element}
    group_order = [x.get('name') for x in group_element]
    kept = []
    for part in ship.findall('part'):
        i = int(part.get('instanceId'))
        if i in removed:
            ship.remove(part)
            continue
        col = color_for_original(part,groups)
        part.find('color').set('hex',col)
        kept.append(i)
    new = defaultdict(list)
    old_max = max(int(p.get('instanceId')) for p in parts)
    for j,panel in enumerate(panels,old_max+1):
        group = 'Deck' if panel.color==DECK_COLOR else group_order[BASE_PAINT.index(panel.color)]
        v = panel.vertices
        if native.volume(v,F)<=1e-9 or normals(v[F[:2]]).sum(0)[2]<=0:
            raise ValueError((j,panel.region,v.round(6).tolist(),native.volume(v,F)))
        p = serialize(j,v,panel.color)
        if group=='Deck':
            p.find('color').set('deckType','Wooden')
        ship.insert(len(ship)-1,p)
        new[group].append(j)
    kept_set=set(kept)
    for group in group_element:
        name = group.get('name')
        previous = [int(x) for x in group.get('ids').split(',')]
        final = [x for x in previous if x in kept_set] + new[name]
        group.set('ids',','.join(map(str,final)))
        if int(group.get('primary')) not in final:
            group.set('primary',str(final[0]))
    if new['Deck']:
        used = {g.get('hotkey') for g in group_element}
        hotkey = next(str(i) for i in range(1,10) if str(i) not in used)
        ET.SubElement(group_element,'group',name='Deck',hotkey=hotkey,primary=str(new['Deck'][0]),
                      ids=','.join(map(str,new['Deck'])))
    ship.set('description','GW96 | Refit bow and stern transitions, refined chine, trapezoid decks')
    ET.indent(doc)
    doc.write(output,encoding='utf-8',xml_declaration=True)
    print('Kept:',len(kept),'replaced:',len(removed),'new:',Counter(p.region for p in panels),'final:',len(kept)+len(panels),flush=True)
    return kept


def main():
    parts,v,colors = load(INPUT)
    ids = np.array([int(p.get('instanceId')) for p in parts])
    id_to_index = {i:k for k,i in enumerate(ids)}
    orthogonal.SOURCE = SOURCE_OBJ
    src = SourceHull()
    aft, aft_removed, aft_rings = aft_repair(src,v,ids,colors,id_to_index)
    chine = RedChine(src,v)
    red, red_rings = chine.build()
    bow_shape = Bow(src,v,chine)
    bow, bow_rings, roof = bow_shape.build()
    bow_removed = set(ids[v[:,:,2].min(1)>=69.9999])
    red_removed = set(ids[(v[:,:,2].min(1)>=39.9999)&(v[:,:,2].max(1)<=70.0001)&
                          (v[:,:,1].min(1)>=2.74999)&(v[:,:,1].max(1)<=6.55001)])
    panels = aft+red+bow
    removed = aft_removed|bow_removed|red_removed
    upward_sources = np.array([w for i,w in zip(ids,v) if i not in removed] +
                              [p.vertices for p in panels])
    decking = decks(upward_sources,roof)
    extra = 1200-(len(parts)-len(removed)+len(panels)+len(decking))
    assert extra>=0, extra
    bow, _, _ = bow_shape.build(extra)
    panels = aft+red+bow+decking
    create_na(parts,panels,removed,CANDIDATE)
    return parts,v,colors,panels,removed


if __name__=='__main__':
    main()
