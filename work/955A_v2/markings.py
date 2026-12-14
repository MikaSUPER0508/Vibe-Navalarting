import numpy as np
from PIL import Image

from core import connected_faces, cross
from details import Surface


class TextureSurface:
    def __init__(self, src):
        refs = src.corners('Hull')
        indexes = refs[:, :, 0]-1
        keep = connected_faces(src.v, indexes)[0]
        self.face = src.v[indexes[keep]]
        coords = src.uv[refs[keep,:,1]-1]*[4096,-2048]+[0,2048]
        self.uv = coords
        self.lo = coords.min(1)
        self.hi = coords.max(1)
        self.den = cross(coords[:,1]-coords[:,0],coords[:,2]-coords[:,0])
        self.image = np.asarray(Image.open(next(src.path.parent.glob('*MainTex.png'))).convert('RGB')).astype(int)
        self.normals = src.n[refs[keep,:,2]-1].mean(1)

    def map(self, pixels):
        p = np.asarray(pixels,float)
        active = (((p >= self.lo-1e-5)&(p <= self.hi+1e-5)).all(1) & (abs(self.den)>1e-5))
        j = np.flatnonzero(active)
        a,b,c = self.uv[j].transpose(1,0,2)
        q = p-a
        u = cross(q,c-a)/self.den[j]
        v = cross(b-a,q)/self.den[j]
        good = (u>=-1e-6)&(v>=-1e-6)&(u+v<=1+1e-6)
        if not good.any():
            return None
        ids = j[good]
        f = self.face[ids]
        point = f[:,0] + u[good,None]*(f[:,1]-f[:,0]) + v[good,None]*(f[:,2]-f[:,0])
        selected = np.argmax(np.linalg.norm(point[:,:2],axis=1))
        return point[selected],self.normals[ids[selected]]

    def components(self):
        bright = (self.image.min(2)>114) & (np.ptp(self.image,axis=2)<35)
        pts = set(map(tuple,np.argwhere(bright[188:1130])))
        components = []
        while pts:
            first = pts.pop()
            queue = [first]
            data = [first]
            while queue:
                y,x = queue.pop()
                for q in ((y,x-1),(y,x+1),(y-1,x),(y+1,x)):
                    if q in pts:
                        pts.remove(q)
                        queue.append(q)
                        data.append(q)
            if len(data)>=5:
                components.append(np.array(data)[:,::-1]+[0,188])
        return sorted(components,key=lambda a:tuple(np.min(a,axis=0))+tuple(np.max(a,axis=0)))


def traces(pixels):
    xs = np.unique(pixels[:,0])
    low,high = [],[]
    for x in xs:
        ys = np.sort(pixels[pixels[:,0]==x,1])
        pivot = len(ys)//2
        # A connected fork can contain the walkway line and an intersecting tick.
        lo,hi = max(0,pivot-3),min(len(ys)-1,pivot+3)
        low.append([x,float(ys[lo])+.1])
        high.append([x,float(ys[hi])+.9])
    return np.array(low),np.array(high)


def paint_strip(ship, group, host, a, b, tint, stats, max_span=2.25):
    if a[0] > b[0]:
        a,b = b,a
    if b[0]-a[0] < .004:
        return

    def heights(row):
        return np.array([host.outward(row[0],u,np.nan) for u in row[1:]])

    def refine(a, av, b, bv, budget):
        if not np.isfinite(np.r_[av,bv]).all():
            return
        mid = (a+b)/2
        mv = heights(mid)
        line_diff = (av+bv)/2-mv
        if not np.isfinite(mv).all():
            return
        error = abs(line_diff).max()
        if budget and (b[0]-a[0] > max_span or error>.0075):
            refine(a,av,mid,mv,budget-1)
            refine(mid,mv,b,bv,budget-1)
            return
        if error > .010:
            return
        h = .0105
        # Uniform floor and cap offsets keep the whole strip visible over the
        # curved base and share exact vertices with the paired section.
        offset = .009
        def points(p,d):
            return [host.xyz(p[0],u,d[i]+o)
                    for i,u in enumerate(p[1:]) for o in (-offset, h)]
        ship.vertices(group,points(b,bv),points(a,av),tint,physical=False)
        stats.append(float(h+max(0.,line_diff.max())))

    refine(a,heights(a),b,heights(b),4)


def transfer(ship, src, hull, *, deck_step=54, max_span=2.25):
    texture = TextureSurface(src)
    tops = Surface(hull,1,1)
    sides = {-1: Surface(hull,0,-1),1: Surface(hull,0,1)}
    stats = []
    sources = {'Deck lines': 0, 'Draft marks': 0}
    for points in texture.components():
        low, high = points.min(0), points.max(0)
        width,height = high-low
        cy = (low[1]+high[1])/2
        white_lines = width>=22 and 1.45*height<=width and (390<cy<552 or 755<cy<912)
        white_ticks = 4<=width<=19 and height<=5 and any(
            abs((low[0]+high[0])/2-x)<=15 for x in (412,2043,3900))
        if not white_lines and not white_ticks:
            continue
        tag = 'Deck lines' if white_lines else 'Draft marks'
        a,b = traces(points)
        mid = texture.map((a[len(a)//2]+b[len(b)//2])/2)
        if mid is None:
            continue
        xyz,n = mid
        # Keep this stripe on its marked side; take upper-surface projection
        # for the horizontal sections of the walking boundary.
        host = tops if abs(n[1])>=abs(n[0]) else sides[1 if xyz[0]>=0 else -1]
        if xyz[1]<0 and host is tops:
            continue
        step = deck_step if white_lines else 30
        ix = np.arange(0,len(a),step)
        ix = np.unique(np.r_[ix,len(a)-1])
        rows = []
        for i in ix:
            q = texture.map(a[i])
            r = texture.map(b[i])
            if q is None or r is None:
                rows.append(None)
                continue
            p = np.array([q[0],r[0]])
            z = p[:,2].mean()
            u = np.sort(p[:,host.side])
            if u[1]-u[0]<.012:
                u = u.mean()+np.array([-.006,.006])
            rows.append(np.r_[z,u])
        before = len(stats)
        for left,right in zip(rows,rows[1:]):
            if left is not None and right is not None and abs(left[0]-right[0])<5.5:
                paint_strip(ship,tag,host,left,right,'CCCABE' if white_lines else 'DDDBD0',stats,max_span)
        if len(stats)>before:
            sources[tag] += 1
    return {'texture_components_placed': sources, 'paint_pieces': len(stats),
            'paint_sampled_lift_max_m': max(stats,default=0.)}
