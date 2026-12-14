import json
import sys
from pathlib import Path

import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0, str(D.parent / 'schlieffen_v37'))
import repair_stages as base
from repair_stages import (Revision, read_path, verts, ng, RED, BELOW, ABOVE, make_child, 
                           memberships, color, solid, seam_distance, hash_bytes, SAVES, OBJ)

base.HERE = D
INPUT = D/'input.na'
RED_DONE = D/'01_fair.na'
STACKS_DONE = D/'02_stacks.na'
FINAL = D/'Schlieffen_V38.na'


def save_report(rev, path, **details):
    rev.details.update(details)
    (D/(path.stem+'_check.json')).write_text(json.dumps(rev.details, indent=2), 'utf-8')
    print(json.dumps(details, ensure_ascii=False, indent=2))


def fair_lines(z, y, bottom, top, incoming, outgoing):
    # Least squares on successive grades and longitudinal slope changes.
    # The four edges are fixed to the existing skins.
    initial = bottom[:,None]+(top-bottom)[:,None]*(y-y[0])/(y[-1]-y[0])
    def residual(grid):
        dy = np.diff(grid, axis=1)/np.diff(y)
        dz = np.diff(grid, axis=0)/np.diff(z)[:,None]
        turn = np.diff(np.c_[incoming,dy,outgoing],axis=1)
        turn[:,0] *= 1.35
        turn[:,-1] *= 2.45
        return np.r_[turn.ravel(), 1.8*np.diff(dz,axis=0).ravel(),
                     .35*np.diff(dy,axis=0).ravel()]
    constant = residual(initial)
    columns = []
    for i,j in np.ndindex(initial[1:-1,1:-1].shape):
        sample = initial.copy()
        sample[i+1,j+1] += 1.
        columns.append(residual(sample)-constant)
    delta = np.linalg.lstsq(np.array(columns).T, -constant, rcond=None)[0]
    result = initial.copy()
    result[1:-1,1:-1] += delta.reshape(result[1:-1,1:-1].shape)
    assert (np.diff(result,axis=1)>0).all() and (np.diff(result,axis=0)<0).all()
    return result


def junctions(parts, rows):
    def profile(i, a, b):
        v = verts(parts[i])
        return (v[b,0]-v[a,0])/(v[b,1]-v[a,1])
    angles = []
    for j, row in enumerate(rows):
        low, high = verts(parts[row[0]])[5,2], verts(parts[row[0]])[1,2]
        z = (low+high)/2
        near = next(i for i in BELOW if verts(parts[i])[1,2] >= z)
        up = base.panel_above(parts, z)
        n = base.side_normal(verts(up),False)
        slopes = [profile(near,5,7)] + [profile(i,5,7) for i in row] + [-n[1]/n[0]]
        angles.append(abs(np.diff(np.degrees(np.arctan(slopes)))))
    a = np.array(angles)[1:]
    return dict(median_worst_turn_per_section_deg=float(np.median(a.max(axis=1))),
                largest_internal_turn_deg=float(a[:,1:-1].max()),
                largest_upper_turn_deg=float(a[:,-1].max()))


def fair():
    r = Revision(INPUT)
    original = [[i,274060+j] for j,i in enumerate(RED)]
    assert {i for i,p in r.parts.items() if color(p)=='FF0000'} == {i for row in original for i in row}
    low = np.vstack([verts(r.parts[i])[5] for i in RED]+[verts(r.parts[RED[-1]])[1]])
    high = np.vstack([verts(r.parts[i])[5] for i in ABOVE])
    z = np.array([87.06,88.595,90.13,91.66,93.195,94.73,96.265,97.8,99.2,
                  100.6,102.,103.33333,104.55,106.])
    y = np.array([4.28,4.52,4.82,5.09,5.29,5.42,5.5])
    bottom,top = [np.interp(z,v[:,2],v[:,0]) for v in (low,high)]
    below = [verts(r.parts[i]) for i in BELOW[:len(RED)]]
    grades = [(v[7,0]-v[5,0])/(v[7,1]-v[5,1]) for v in below]
    last = below[-1]
    grades.append((last[3,0]-last[1,0])/(last[3,1]-last[1,1]))
    incoming = np.interp(z,low[:,2],grades)
    outgoing = []
    for station in z:
        n = base.side_normal(verts(base.panel_above(r.parts, station)),False)
        outgoing.append(-n[1]/n[0])
    x = fair_lines(z,y,bottom,top,incoming,outgoing)
    points = [np.c_[row,y,np.full(len(y),station)] for row,station in zip(x,z)]
    rows = []
    for k, (a,b) in enumerate(zip(points,points[1:])):
        old,upper = original[k]
        ids = []
        for j in range(len(y)-1):
            v = solid(a,b,j)
            if j in (0,len(y)-2):
                i = old if j==0 else upper
                r.mesh(i,v)
            else:
                i = r.add(make_child(r.parts[old], r.next_id,v,'FF0000'),memberships(r,old))
            ids.append(i)
        rows.append(ids)
    parts = r.commit(RED_DONE)
    gaps = []
    for k,row in enumerate(rows):
        for j,i in enumerate(row):
            v = verts(parts[i])
            if k:
                gaps.append(seam_distance(v[4:],verts(parts[rows[k-1][j]])[:4]))
            if j:
                gaps.append(seam_distance(v[[0,1,4,5]],verts(parts[row[j-1]])[[2,3,6,7]]))
            if k in (0,len(rows)-1):
                end = verts(parts[273865])[:4] if k==0 else verts(parts[1418])[4:]
                for q in v[4:] if k==0 else v[:4]:
                    a,b = end[[1,3]] if q[0]>0 else end[[0,2]]
                    gaps.append(seam_distance(q, a+(b-a)*(q[1]-a[1])/(b[1]-a[1])))
    for j,idx,edge in [(0,5,low),(-1,7,high)]:
        for sign in (1,-1):
            side = idx if sign==1 else idx-1
            arr = np.vstack([verts(parts[row[j]])[side] for row in rows]+[verts(parts[rows[-1][j]])[side-4]])
            for station in np.union1d(arr[:,2],edge[:,2]):
                joint = [np.array([np.interp(station,v[:,2],v[:,0])*s,
                                   np.interp(station,v[:,2],v[:,1]),np.clip(station,v[0,2],v[-1,2])])
                         for v,s in [(edge,sign),(arr,1)]]
                gaps.append(seam_distance(*joint))
    assert max(gaps)<.001, max(gaps)
    before,after = junctions(r.parts,original), junctions(parts,rows)
    assert after['largest_internal_turn_deg'] < before['largest_internal_turn_deg']
    save_report(r,RED_DONE,before=before,after=after,seam_mm=max(gaps)*1000,
                rows=rows,station_z=z.tolist(),levels=y.tolist())


if __name__ == '__main__':
    fair()
