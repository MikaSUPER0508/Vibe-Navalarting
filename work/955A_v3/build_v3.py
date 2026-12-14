import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import numpy as np

HERE = Path(__file__).resolve().parent
V2 = HERE.parent/'955A_v2'
sys.path.insert(0,str(V2))
from core import HULL, SAIL, RadialBody, Ship, Source, digest, mesh
from build import Build
from details import Surface, fittings
from hybrid import LEVELS, hull_ellipse, max_width, ring_end, slab_rows, type0_body
from markings import transfer

EXCLUDED = {'Round hull','Main hull','Sail','Masts','Sail fittings','Hull fittings',
            'Deck hatches','Bow fairings','Deck lines','Draft marks','Pump-jet static details'}
SLOT = [68.008,68.103,71.526,71.615]
SLOT_TRANSITION = [67.25,*SLOT,72.1]
APERTURE_Y = [-.001,.902]
CORE_WIDTH = 6.421


class HullSections(RadialBody):
    @lru_cache(None)
    def ring(self,z):
        points, center = self.raw(z)
        points = points.copy()
        if -13.0 < z < 16.4:
            w = (z+13.0)/29.4
            points = (1-w)*self.raw(-13.0)[0]+w*self.raw(16.4)[0]
        angle = np.mod(np.degrees(self.angles)+180,360)-180
        for lo,hi,bottom,top in (
            (-53.3,-48.,30.,66.),(-44.1,-41.9,-30.,-4.),(50.,52.,30.,66.),
            (65.8,67.49,36.,69.),(67.84,71.79,-8.,12.),
        ):
            if lo<z<hi:
                right = np.flatnonzero((angle>=bottom)&(angle<=top))
                idx = np.unique(np.r_[right,self.mirror[right]])
                w = (z-lo)/(hi-lo)
                points[idx] = (1-w)*self.raw(lo)[0][idx]+w*self.raw(hi)[0][idx]
        return np.c_[points,np.full(len(points),z)],np.r_[center,z]


def width_error(profile, rows):
    rim = np.r_[rows[:,[1,0]],(rows[:,[1,0]]*[-1,1])[::-1]]
    edge = np.roll(rim,-1,axis=0)-rim
    p = profile[:,None,:2]-rim
    t = np.clip((p*edge).sum(2)/np.maximum((edge*edge).sum(1),1e-15),0,1)
    return np.linalg.norm(p-t[:,:,None]*edge,axis=2).min(1)


def compact_levels(body):
    profiles = [body.ring(float(z))[0] for z in np.linspace(-64,71,28)]
    options = []
    for angle in LEVELS:
        if angle%15==0 or angle==7.5:
            continue
        trial = LEVELS[LEVELS!=angle]
        residual = np.concatenate([width_error(p,slab_rows(p,trial,compensate=True)) for p in profiles])
        options.append((np.percentile(residual,95)+.25*np.mean(residual),angle))
    _,angle = min(options)
    return LEVELS[LEVELS!=angle],[angle]


def row_points(lo,hi,z):
    y0,w0 = lo
    y1,w1 = hi
    return [[-w0,y0,z],[w0,y0,z],[-w1,y1,z],[w1,y1,z]]


def write_slabs(ship,name,zs,rows,color,slot_band=None):
    def edge(z,row,band,inside):
        a,b = row[band:band+2].copy()
        if inside and band==slot_band:
            cut = np.interp(z,SLOT,[0,1,1,0])
            a[1] -= cut*max(0,a[1]-CORE_WIDTH)
            b[1] -= cut*max(0,b[1]-CORE_WIDTH)
        return row_points(a,b,z)

    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        inside = slot_band is not None and SLOT[0]<=zs[i]<zs[i+1]<=SLOT[-1]
        for j in range(len(a)-1):
            shade = '23282B' if inside and j==slot_band else color
            ship.vertices(name,edge(zs[i+1],b,j,inside),edge(zs[i],a,j,inside),shade)


def part_triangles(ship,*groups):
    by_id = {int(p.get('instanceId')):p for p in ship.ship.findall('part')}
    selected = []
    for name in groups:
        for iid in ship.groups[name]:
            v,f = mesh(by_id[iid])
            selected.append(v[f])
    return np.concatenate(selected)


def build_shell(ship,src):
    tube_caps = [src.whole(n) for n in src.objects if n.startswith('Tube_')]
    body = HullSections(np.r_[src.components('Hull')[0],*tube_caps],96,'hull')
    a,b,c,d = -66.7,72.1,82.12,84.78
    tail = [body.lo+.0006,-77.,-73.45,-70.,a]
    bow = [b,74.55,76.12,77.72,79.13,80.4,81.35,c]
    tip = [d,84.92,85.02,85.09,85.126,85.135,body.hi-.0004]
    levels, removed = compact_levels(body)

    @lru_cache(None)
    def ellipse(z):
        rc = hull_ellipse(body,z)
        rc[:2] *= 1.00428
        if z==b:
            _, ry, cy = hull_ellipse(body,bow[1])
            top = cy+1.00428*ry+.0001
            bottom = rc[2]-rc[1]
            rc[1:] = (top-bottom)/2,(top+bottom)/2
        return rc

    ends, round_ids = {}, []
    for zs in (tail,bow,tip):
        pieces = [type0_body(ship,lo,hi,ellipse(lo),ellipse(hi),HULL)
                  for lo,hi in zip(zs,zs[1:])]
        ends[zs[0]] = ring_end(pieces[0][1],zs[0])
        ends[zs[-1]] = ring_end(pieces[-1][1],zs[-1])
        round_ids.extend(iid for iid,_ in pieces)

    def shell_ring(z):
        ring = body.ring(float(z))[0].copy()
        if -12.8<z<16.1:
            sink = .038*min(1.,(z+12.8)/.8,(16.1-z)/.8)
            ring[:,1] -= sink*np.clip((ring[:,1]-6.4)/1.4,0,1)
        return slab_rows(ring,levels,ends.get(z),compensate=True)

    anchors = [-63.7,-62,-59.3,-56.1,-52,-46,-41,-35,-21,-13,-11.9,15.2,16.4,29,
               45,52.3,58.6,63.8,*SLOT_TRANSITION[:-1]]
    central,_ = body.select(a,b,anchors,29,.087,.22,.18)
    nose,_ = body.select(c,d,[82.5,82.95,83.35,83.78,84.22,84.50],8,.085,.09,.12)
    middle = int(np.flatnonzero(levels==0)[0])
    mid_rows = []
    for z in central:
        row = shell_ring(z)
        weight = np.interp(z,[SLOT_TRANSITION[0],SLOT[0],SLOT[-1],b],[0,1,1,0])
        if weight > 0:
            y = (1-weight)*row[middle:middle+2,0]+weight*np.array(APERTURE_Y)
            x = np.interp(y,row[:,0],row[:,1])
            row[middle:middle+2] = np.c_[y,x]
        assert (np.diff(row[:,0])>0).all(),(z,row.tolist())
        mid_rows.append(row)
    write_slabs(ship,'Main hull',central,mid_rows,HULL,middle)
    write_slabs(ship,'Main hull',nose,[shell_ring(z) for z in nose],HULL)
    return {
        'center':central.tolist(),'bow_recesses':nose.tolist(),'round':[tail,bow,tip],
        'round_ids':round_ids,'hull_levels_deg':levels.tolist(),'removed_levels_deg':removed,
    }


def build_sail(ship,src,hull):
    sail = RadialBody(src.components('Sail_Submerged')[0],56,'sail')
    zs,_ = sail.select(sail.lo+.012,sail.hi-.004,
        [24.07,24.20,24.43,25.7,27.35,36.4,39.2,41.8,43.5,44.70,44.92,45.12,45.38],
        21,.088,.085,.062)
    deck = Surface(hull)
    levels = np.array([-90,-64,-34,0,28,55,72,83,90])
    rows=[]
    for z in zs:
        profile = sail.ring(float(z))[0]
        origin = profile[:,1].min()
        top = profile[:,1].max()
        low = min(top-.19,max(origin,deck.outward(z,0,origin)-.19))
        # Refit only the part of the sail above its embedded foot.
        sample_y = (top+low)/2+(top-low)/2*np.sin(np.radians(levels))
        width = max_width(profile[:,:2],np.minimum(sample_y,top-1.0e-7))
        rows.append(np.c_[sample_y,width])
    write_slabs(ship,'Sail',zs,rows,SAIL)
    return zs.tolist()


def build_planes(ship,src):
    adapter = SimpleNamespace(part=ship.vertices)
    for side in ('Port','Starboard'):
        Build.foil(adapter,'Forward dive planes',src.whole('Fwd_Plane_'+side),0,7,
                   [0,.08,.26,.49,.73,.91,1],'292E31')
        Build.foil(adapter,'Bow pocket doors',src.whole('Fwd_Door_'+side),0,5,
                   [0,.12,.36,.65,.89,1],'2A2E31')


def run(baseline, reference, output):
    src = Source(reference)
    ship = Ship(baseline,excluded=EXCLUDED,description='955A V3 | submerged exterior')
    stations = build_shell(ship,src)
    hull = part_triangles(ship,'Main hull','Round hull')
    stations['sail'] = build_sail(ship,src,hull)
    sail = part_triangles(ship,'Sail')
    fittings(ship,src,hull,sail,submerged=True)
    build_planes(ship,src)
    marks = transfer(ship,src,hull,deck_step=78,max_span=3.50)
    path = output/'955A_V3.na'
    groups = ship.write(path)
    np.savez_compressed(output/'Planned701.npz',ids=list(ship.planned),vertices=list(ship.planned.values()))
    report = {'baseline':str(baseline),'baseline_sha256':digest(baseline),
              'reference':str(reference),'reference_sha256':digest(reference),
              'candidate_sha256':digest(path),'stations_m':stations,'groups':groups,
              'removed_ids':ship.removed,'pocket_z_m':SLOT,'pocket_y_m':APERTURE_Y,
              'pocket_inner_half_width_m':CORE_WIDTH,**marks}
    (output/'Build.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf-8')
    print(json.dumps({**groups,'total':sum(groups.values())},indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('baseline',type=Path)
    parser.add_argument('reference',type=Path)
    parser.add_argument('--out',default=HERE,type=Path)
    a=parser.parse_args()
    run(a.baseline.resolve(),a.reference.resolve(),a.out.resolve())
