import numpy as np

from base import V10_BUILD, V12, HULL, WATER, SHELL, roles, slab_shell
from fair_curves import pchip
from loft import group_and_paint, perimeter

PROFILE = V10_BUILD["end_profiles"]["艏"]
LEVELS = np.asarray(PROFILE["course_y_m"])
ROOT = PROFILE["splice_z_m"]
OLD = np.asarray(PROFILE["guide_rings"])
INHERITED = np.asarray(V12["bow"]["complete_rings"])
ROOF = np.asarray(V12["bow"]["roof"])
TIP = float(ROOF[-1,2])


def bow_grid(extra=()):
    # The diagonal frames share the same longitudinal rake across every course.
    stations = np.unique(np.r_[OLD[-1,:9,2], 133.68, ROOF[:,2], 
                                132.65,extra])
    # Two archived wood boundaries 0.000017 m apart encode the same break.
    stations = stations[np.r_[True,np.diff(stations)>.00007]]
    t = (stations-ROOT)/(TIP-ROOT)
    rake = t*t*(2.-t)
    rows = []
    offset = int(np.searchsorted(LEVELS,1.04))
    for k,(y,row) in enumerate(zip(LEVELS,OLD)):
        data = row.copy()
        if k>=offset:
            data = np.r_[data[:8],INHERITED[k-offset]]
        if k==len(LEVELS)-1:
            data = np.r_[OLD[-1,:8],ROOF-[0.,.11,0.]]
            keep = np.r_[True,np.diff(data[:,2])>.00007]
            data = data[keep]
        z = stations-(TIP-data[-1,2])*rake
        if k==len(LEVELS)-1:
            # Match the existing deck rim and its cutouts exactly.
            x = np.interp(z,data[:,2],data[:,0])
            h = np.interp(z,data[:,2],data[:,1])
        else:
            x = pchip(data[:,2],data[:,0],z)
            h = np.full(len(z),y)
        q = np.c_[x,h,z]
        q[0] = row[0]
        rows.append(q)
    return stations,np.asarray(rows)


def fore_shell(edit, extra=()):
    remove=roles(edit,lambda g,r:(r in ("艏船体","艏外板","艏艏柱","前艏全宽实心六面体") or
                                      (r.startswith(("艏左舷","艏右舷")) and "锚" in r
                                       and r.endswith(("锚穴同面外缘","源形深锚窝侧壁","锚窝承托底板")))))
    edit.remove(remove,"重排完整共斜截面并重雕锚窝")
    stations,grid=bow_grid(extra)
    i0,i1=np.searchsorted(LEVELS,(4.28,LEVELS[-1]))
    j0,j1=np.searchsorted(stations,(132.65,140.2265))
    assert j0<j1
    pocket=perimeter(grid[i0:i1+1,j0:j1+1])
    for i,(lo,hi) in enumerate(zip(grid,grid[1:])):
        group,paint=group_and_paint(LEVELS[i])
        for j in range(len(stations)-1):
            if i0<=i<i1 and j0<=j<j1:
                continue
            q = lo[j],lo[j+1],hi[j+1],hi[j]
            # Preserve an empty path for the anchor tubes. Forward of the
            # anchoring equipment and below its bottom the beam is solid.
            hollow = i>=i0 and stations[j+1]>=127. and stations[j]<140.2265
            if hollow:
                for side in (1.,-1.):
                    slab_shell(edit,*q,group,paint,"艏共斜截面锚道外板",side)
            else:
                slab_shell(edit,*q,group,paint,"艏共斜截面全宽船体")
    edit.plan["bow"]=dict(deck_stations_m=stations.tolist(), complete_rings=grid.tolist(),
                          roof=ROOF.tolist(), pocket=list(map(int,(i0,i1,j0,j1))), splice_m=ROOT)
    return pocket,grid[i0:i1+1,j0:j1+1]

