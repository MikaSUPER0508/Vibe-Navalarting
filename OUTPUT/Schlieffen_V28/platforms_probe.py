from collections import defaultdict

import numpy as np
from shapely import get_parts, set_precision
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union

from geometry import HERE, OBJ, color, deck_polygons, document, load_source, part_triangles, projected_union, profile
from study import AFT, AFT_ALLOY, AFT_WOOD, FORWARD, FORWARD_ALLOY, FORWARD_WOOD


def bounds(t):
    return t.min(axis=(0, 1)), t.max(axis=(0, 1))


def main():
    _, _, parts, groups = document(HERE/'input.na')
    geo = part_triangles(parts)
    source = load_source(OBJ, {FORWARD, AFT})
    membership = {int(pid): g for g, group in groups.items() for pid in group.get('ids').split(',') if pid.strip('-').isdigit()}
    for ya,yb,za,zb in [(10.19,10.411,25,35.0),(12.565,12.811,22,35.0),(15.15,15.21,26.6,33),(18.14,18.38,4.25,19.34),(18.14,18.38,-21.76,-3.3)]:
        print('\n',ya,yb,za,zb)
        for ident, t in geo.items():
            lo,hi = bounds(t)
            if lo[1] <= yb and hi[1] >= ya and lo[2] <= zb and hi[2] >= za and (parts[ident].get('id')!='701' or (lo[1]>=ya-.12 and hi[1] <= yb+.12)):
                print(ident,parts[ident].get('id'),color(parts[ident]),membership.get(ident,'-'),lo.round(4),hi.round(4))

    for stage_id in (62076,62077,62078,62084,62085,62086):
        t = geo[stage_id]
        print('\nStair',stage_id)
        for y in [10.238,10.379,10.406,12.577,12.778,12.806,14.978,15.18]:
            sec = profile(t, 1, y+0.000003)
            if len(sec):
                print(y, np.round(bounds(sec),4), np.round(np.unique(sec[:,:,2].ravel().round(4)),4).tolist())

    for stage_id, label, za, zb, mat in [(270070,FORWARD,4.15,19.25,FORWARD_WOOD),(270071,AFT,-21.45,-3.25,AFT_WOOD)]:
        print('\nFunnel',stage_id)
        t = geo[stage_id]
        for y in (18.149,18.2415,18.334):
            sec = profile(t,1,y)
            wires = unary_union([set_precision(LineString(s[:,[0,2]]),.00001) for s in sec])
            polygons=sorted(polygonize(wires),key=lambda p:p.area,reverse=True)
            print(y, [(len(p.exterior.coords),round(p.area,4),tuple(round(x,4) for x in p.bounds)) for p in polygons[:4]])
        for key in (mat,FORWARD_ALLOY if label==FORWARD else AFT_ALLOY):
            t=source[label,key]
            for y in (18.149,18.234,18.3345):
                shape=deck_polygons(t,y).intersection(box(-9,za,9,zb))
                print('OBJ',key[:8],y)
                for p in get_parts(shape):
                    if p.geom_type=='Polygon' and p.area>.05:
                        print(len(p.exterior.coords),round(p.area,4),p.bounds,'holes',[(round(Polygon(hole).area,4),list(hole.coords)) for hole in p.interiors if Polygon(hole).area>.05])


if __name__=='__main__':
    from shapely.geometry import Polygon
    main()
