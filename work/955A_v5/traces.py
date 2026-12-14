import numpy as np

from core import F, cross, volume
from details import Surface

DARK = '14181A'
WHITE = 'C5C2B8'
TRIM = 'B9B8B0'


class Strokes:
    def __init__(self, ship, host):
        self.ship, self.host = ship, host

    def path(self, name, points, width, shade, *, loop=False, relief=.013, error=.013):
        uv=np.asarray(points,float)
        if loop:
            uv=np.r_[uv[-1:],uv,uv[:1]]
        d=np.diff(uv,axis=0)
        d/=np.linalg.norm(d,axis=1)[:,None]
        n=d[:,[1,0]]*[-1,1]
        middle=n[:-1]+n[1:]
        middle/=np.maximum(.60,np.sum(middle*n[1:],axis=1))[:,None]
        normals=np.r_[n[:1],middle,n[-1:]]
        edges=uv[:,None,:]+normals[:,None,:]*np.array([-width/2,width/2])[None,:,None]
        if loop:
            edges=np.r_[edges[1:-1],edges[1:2]]
        ids=[]
        for a,b in zip(edges,edges[1:]):
            self.segment(name,a,b,shade,ids,relief,error)
        return ids

    def segment(self, name, a, b, shade, ids, relief, error, depth=0):
        def paired(vertices):
            result=[]
            for u,z in vertices:
                y=self.host.outward(float(z),float(u))
                if y is None:
                    raise ValueError(f'{name}: no support at {(u,z)}')
                result.append([self.host.xyz(z,u,y-.029),self.host.xyz(z,u,y+relief)])
            return np.asarray(result)
        va,vb=paired(a),paired(b)
        m=(a+b)/2
        vm=paired(m)
        # Check the outer surface along the actual stroke, including both edges.
        err=np.abs((va[:,1,self.host.depth]+vb[:,1,self.host.depth])/2-vm[:,1,self.host.depth]).max()
        if err>error and depth<4:
            self.segment(name,a,m,shade,ids,relief,error,depth+1)
            self.segment(name,m,b,shade,ids,relief,error,depth+1)
            return
        if self.host.depth==2:
            quad=np.r_[va,vb]
            ids.append(self.ship.vertices(name,quad[:,1],quad[:,0],shade,physical=False))
            return
        candidates=[(va,vb),(np.array([va[0],vb[0]]),np.array([va[1],vb[1]]))]
        for first,last in candidates:
            if first[:,:,2].mean()>last[:,:,2].mean():
                first,last=last,first
            if last[:,:,2].mean()-first[:,:,2].mean()<.00008:
                continue
            # At each face both points are ordered in the same lateral direction.
            widths=[np.diff(row[:,0,self.host.side])[0] for row in (first,last)]
            if widths[0]*widths[1]>1e-10:
                verts=np.r_[last.reshape(4,3),first.reshape(4,3)]
                if volume(verts,F)<0:
                    verts=verts[[1,0,3,2,5,4,7,6]]
                faces=verts[F[:2]]
                if (np.cross(faces[:,1]-faces[:,0],faces[:,2]-faces[:,0])[:,2]>0).all():
                    ids.append(self.ship.vertices(name,verts[:4],verts[4:],shade,physical=False))
                    return
        raise ValueError(f'{name}: folded stroke at {m.tolist()}')


HATCH = [(1,1),(77,1),(78,85),(75,107),(66,122),(54,131),(39,136),
         (24,133),(12,125),(4,111),(0,90)]
EARS = [[(78,68),(83,71),(82,76),(78,78)],
        [(70,114),(79,123),(75,129),(65,122)],
        [(43,136),(44,141),(49,141),(50,135)]]


def deck_hatches(ship, tex, hull):
    strokes=Strokes(ship,Surface(hull))
    signs={-1:np.arange(480,635,2),1:np.arange(677,833,2)}
    # The main UV chart is rectangular in Z across this bay. The continuous
    # centerline supplies Z even where the texture chart has a cover cutout.
    cross_x={}
    for sign,ys in signs.items():
        samples=[(y,p[0][0]) for y in ys if
                 (p:=tex.map((1799,y))) is not None]
        cross_x[sign]=np.asarray(samples).T
    result={}
    for hatch,x in enumerate([1739.5,1824.5,1910.5,1996.5,2082.5,2168.5,2253.5,2339.5],1):
        for sign in (-1,1):
            def trace(pixels):
                px,py=np.asarray(pixels).T
                ys=487.5+py
                if sign>0:
                    ys=1311.5-ys
                zz=[tex.map((x+dx,655.5))[0][2] for dx in px]
                xx=np.interp(ys,*cross_x[sign])
                return np.c_[xx,zz]
            ids=strokes.path('Deck cover outlines',trace(HATCH),.037,DARK,loop=True,
                             relief=.024,error=.029)
            for ear in EARS:
                ids+=strokes.path('Deck cover outlines',trace(ear),.026,DARK,
                                  relief=.020,error=.028)
            result[f'{sign:+d}/{hatch}']=ids
    return result


# Hand traced from the atlas. Local outlines over the main bow skin.
BOW_D = [
    [(99,459),(118,474),(139,486),(147,493),(151,504),(150,515),(143,521),
     (128,516),(111,507),(99,500)],
    [(96,518),(117,532),(138,540),(146,549),(149,559),(146,569),(138,573),
     (117,567),(96,561)],
    [(95,573),(118,582),(138,588),(146,596),(149,607),(145,618),(137,622),
     (114,620),(95,614)],
]
CENTER=[(46,613),(58,618),(88,624),(121,629),(162,631),(203,633),(204,655),
        (203,678),(162,680),(121,682),(88,687),(58,693),(46,697),
        (37,689),(31,671),(29,655),(31,639),(37,622)]


def convex_outline(points):
    uv=sorted({tuple(p) for p in np.round(points,5)})
    def half(seq):
        contour=[]
        for p in map(np.asarray,seq):
            while len(contour)>1 and cross(contour[-1]-contour[-2],p-contour[-1])<.00018:
                contour.pop()
            contour.append(p)
        return contour
    p=np.array(half(uv)[:-1]+half(reversed(uv))[:-1])
    return p


class BowSkin:
    depth=2

    def __init__(self,hull):
        self.surface=Surface(hull[:,:,[0,2,1]])

    def outward(self,y,x):
        return self.surface.outward(y,x)

    def xyz(self,y,x,z):
        return np.array([x,y,z])


def bow_details(ship, src, tex, hull):
    top=Surface(hull)
    strokes=Strokes(ship,top)
    front=Strokes(ship,BowSkin(hull))
    result={}
    for name in (n for n in src.objects if n.startswith('Tube_')):
        source=src.components(name)[0]
        p=convex_outline(source[:,:,:2].reshape(-1,2))
        result[name]=front.path('Bow cover outlines',p,.041,DARK,loop=True,
                                relief=.014,error=.018)
    for side in (-1,1):
        for i,outline in enumerate(BOW_D,1):
            uv=np.asarray(outline,float)
            if side>0:
                uv[:,1]=1311.5-uv[:,1]
            path=[tex.map(p)[0][[0,2]] for p in uv]
            result[f'deck/{side:+d}/{i}']=strokes.path('Bow cover outlines',path,.040,DARK,
                                                     loop=True,relief=.034,error=.030)
    path=[tex.map(p)[0][[0,2]] for p in CENTER]
    result['center']=strokes.path('Bow cover outlines',path,.040,DARK,loop=True,
                                  relief=.026,error=.027)
    for u,y in ((45,616),(109,628),(170,631)):
        path=[tex.map((u,v))[0][[0,2]] for v in (y,655.75,1311.5-y)]
        result['center']+=strokes.path('Bow cover outlines',path,.034,DARK,
                                       relief=.021,error=.026)
    return result
