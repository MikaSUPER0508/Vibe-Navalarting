from pathlib import Path
import sys
import json

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'grozovoi_v10'))
import build_v10 as previous
from build_v10 import B, N, R, T, read, canonical, jacobian_min

OUT = D.parents[1] / 'outputs' / 'Grozovoi_V11'
MODEL = OUT / 'Grozovoi_V11.na'
AFT = 43.0
FORWARD = 55.47
MIDBODY = [*range(175, 180), 2737, *range(185, 190), 2739, *range(195, 200), 2741]
BOW = list(range(5009, 5023))
STEM = {1: (5176, 5123), -1: (5177, 5124)}
STEM_IDS = [i for pair in STEM.values() for i in pair]
REPLACED = {'Hull Midbody': MIDBODY, 'Bow Hull': BOW + STEM_IDS}


def smoothstep(x):
    t = np.clip(x, 0., 1.)
    return t*t*(3.-2.*t)


def exterior_at(section, y):
    return max(B.cross_values(section, 1, y, 0))


def end_row(parts, ids, z):
    points = np.vstack([R.actual(parts[i])[0] for i in ids])
    points = points[(abs(points[:, 2]-z) < 1e-6) & (points[:, 0] > 0)]
    y = np.unique(points[:, 1].round(6))
    return np.array([points[abs(points[:, 1]-h)<1e-6][np.argmax(points[abs(points[:, 1]-h)<1e-6, 0])] for h in y])


def fraction_range(y, limits):
    low, high = limits
    return np.interp(y, [low, 0., high], [0., .5, 1.])


def heights(f, limits):
    low, high = limits
    return np.interp(f, [0., .5, 1.], [low, 0., high])


def make_rows(parts):
    ids = MIDBODY + BOW
    shoulders = np.array([43., 45., 47., 48.75, 50.5, 51.75, 53., 55.47])
    endpoints = [end_row(parts, ids, z) for z in shoulders]
    ends = [previous.prune(r,tol=.0003) for r in (endpoints[0], endpoints[-1])]
    base_sections = [0, 2, 4, 6, 7]
    lower = np.array([endpoints[k][0] for k in base_sections])
    upper = np.array([e[-1] for e in endpoints])
    joints = np.unique(np.r_[np.linspace(AFT, FORWARD, 18), shoulders].round(8))
    baseline = np.concatenate([v[f] for v,f in (R.actual(parts[i]) for i in ids)])
    knots = np.unique(np.r_[np.linspace(0, 1, 9), *[fraction_range(e[:,1], e[[0,-1],1]) for e in ends]].round(8))
    knots = knots[np.r_[True, np.diff(knots)>1e-6]]
    rows = []
    for z in joints:
        rails = np.array([[np.interp(z, shoulders[base_sections], lower[:, j]) for j in range(2)],
                          [np.interp(z, shoulders, upper[:, j]) for j in range(2)]])
        y = heights(knots, rails[:, 1])
        if z==AFT or z==FORWARD:
            e = ends[int(z==FORWARD)]
            x = np.interp(y,e[:,1],e[:,0])
        else:
            target = B.cut(T,z)[0]
            old = B.cut(baseline,z + 1e-7 if z in shoulders else z)[0]
            x0 = np.array([exterior_at(old,h) if k not in (0,len(y)-1) else rails[int(k>0),0]
                           for k,h in enumerate(y)])
            x1 = np.array([exterior_at(target,h) for h in y])
            taper = smoothstep((z-AFT)/2.8) * smoothstep((FORWARD-z)/.8)
            taper *= smoothstep(knots/.26) * smoothstep((1.-knots)/.20)
            x = x0 + taper * (x1 - x0)
        rows.append(np.array([x,y,np.full_like(y,z)]).T)
    return joints, np.array(rows)



def stem_patch(ship):
    cut_y = .24
    joint_y = -.0015
    for sign, (lower, upper) in STEM.items():
        old = []
        for ident, limit, side in [(lower,-cut_y,-1), (upper,cut_y,1)]:
            v,f = R.actual(ship.parts[ident])
            t = v[f[:2]]
            old.append(t)
            for tri in t:
                clip=B.clip(tri,1,limit,side)
                for k in range(1,len(clip)-1):
                    stem_triangle(ship,clip[[0,k,k+1]])
            ship.remove(ident,'Restore the original shoulder of the stem at the waterline')
        heights = [-cut_y, joint_y, 0., cut_y]
        cuts = []
        old_limits = []
        for y in heights:
            mesh = old[int(y>=joint_y)]
            sliced = B.cut(mesh,y+(1e-6 if y==joint_y else 0.),axis=1)[0]
            points = np.unique(sliced.reshape(-1,3).round(8),axis=0)
            pts = points[np.argsort(points[:,0]*sign)]
            pts[:,1] = y
            old_limits.append(pts[[0,-1]].copy())
            cuts.append(pts)
        fractions = [.61]
        for cut in cuts:
            f = (cut[:,0]-cut[0,0])/(cut[-1,0]-cut[0,0])
            fractions.extend(t for t in f[1:-1] if .025 < t < .975)
        f=np.unique(np.r_[0.,np.round(fractions,6),1.])
        f=f[np.r_[True,np.diff(f)>.013]]
        rows=[]
        for k,(y,cut,ends) in enumerate(zip(heights,cuts,old_limits)):
            x=np.interp(f,[0,1],ends[:,0])
            z=np.interp(sign*x,sign*cut[:,0],cut[:,2])
            if k in (1,2):
                src = B.cut(T,y+1e-8,axis=1)[0]
                z[1:-1] = [max(B.cross_values(src,0,val,2)) for val in x[1:-1]]
            rows.append(np.c_[x,np.full_like(x,y),z])
        for a,b in zip(rows,rows[1:]):
            for j in range(len(a)-1):
                stem_triangle(ship,np.array([a[j],a[j+1],b[j]]))
                stem_triangle(ship,np.array([b[j],a[j+1],b[j+1]]))


def stem_triangle(ship, tri):
    if B.normal(tri)[2]<0:
        tri=tri[[0,2,1]]
    previous.emit_plate(ship,tri,tri+[0,0,-.024],'Bow Hull',R.HULL,'Solid OBJ-backed stem plate')


def build():
    R.INPUT, R.OUT, R.MODEL = previous.MODEL, OUT, MODEL
    ship = R.Ship()
    for group, ids in REPLACED.items():
        assert set(ids) <= set(ship.groups[group])
    stations, rows = make_rows(ship.parts)
    for id_ in MIDBODY+BOW:
        ship.remove(id_, 'Replace the bow waterline belt with OBJ-guided cross sections')
    for k, (rear, front) in enumerate(zip(rows, rows[1:])):
        group = 'Hull Midbody' if stations[k] < previous.FWD else 'Bow Hull'
        for lower, upper in zip(range(len(rear)-1), range(1,len(rear))):
            def cap(row):
                p = row[[upper,upper,lower,lower]].copy()
                p[[1,3],0] *= -1
                return p
            ship.solid(np.vstack((cap(front),cap(rear))), group, 'Refaired bow waterline belt')
    stem_patch(ship)
    ship.finish()
    root = R.ET.parse(MODEL)
    root.find('ship').set('description', 'Grozovoi V11 | Bow waterline belt refaired against the original OBJ')
    root.write(MODEL, encoding='utf-8', xml_declaration=True)
    return stations, rows


if __name__ == '__main__':
    z, rows = build()
    np.savez(D/'loft.npz', stations=z, rows=rows)
    print(len(z), rows.shape, MODEL)
