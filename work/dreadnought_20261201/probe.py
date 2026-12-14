import numpy as np
from source_geometry import hull_and_groups, slice_segments, HULL_COMPONENTS

hull, groups, parts = hull_and_groups()


def cut(segments, axis, k):
    a, b = segments[:, 0], segments[:, 1]
    keep = (a[:, axis] < k) != (b[:, axis] < k)
    a, b = a[keep], b[keep]
    q = (k - a[:, axis]) / (b[:, axis] - a[:, axis])
    return a + (b-a)*q[:, None]


if __name__ == '__main__':
    for z in [-79.31,-79,-78.5,-78,-77,-76,-75,-73,-71,-69,-67,-64,-60,-55,-50,-45,-40,-30,-20,0,10,20,30,34.86,36,39,42.331,43,48,54,60,66,70,74,76,78,79,80,80.5,80.9,81.005]:
        seg = slice_segments(hull, 2, z)
        pts = seg.reshape(-1, 3)
        if not len(pts):
            continue
        ymin, ymax = pts[:, 1].min(), pts[:, 1].max()
        row = []
        for y in [-8.8,-8.5,-8,-7,-6,-5,-4,-3,-2,0,2,4,4.4,4.8,5.2,6,7,7.4]:
            m = cut(seg, 1, y)
            row.append(f'{abs(m[:,0]).max():5.2f}' if len(m) else '  -- ')
        print(f'{z:7.3f} {ymin:6.3f} {ymax:6.3f} |', ' '.join(row))
    print('End bounds by y')
    for y in np.arange(-8.8, 7.7, 0.5):
        s = slice_segments(hull, 1, y).reshape(-1, 3)
        print(f'{y:6.2f}', np.round([s[:,2].min(),s[:,2].max(),abs(s[:,0]).max()],3))
    print('Selected structural groups and components')
    for key, comp in parts.items():
        long = []
        for i, t in enumerate(comp):
            if HULL_COMPONENTS.get(key) == i:
                continue
            pts = t.reshape(-1,3)
            lo, hi = pts.min(0),pts.max(0)
            area = np.linalg.norm(np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0]),axis=1).sum()/2
            if area >= 12 and hi[1] > 6.5 and lo[2] > -54 and hi[2] < 55:
                long.append((i,len(t),round(area,1),lo.round(2).tolist(),hi.round(2).tolist()))
        if long:
            print(key)
            for x in long:
                print(*x)
