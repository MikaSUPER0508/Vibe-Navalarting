from collections import Counter
from probe import native,np,F
from sculpt import Decks,groups,ids
from study import texture
from paint_study import projected_deck

ACCENT="C3BDA1"
WARNING="A94D41"
DECK="Main deck"


def clip(q,axis,limit,direction):
    p=[]
    for a,b in zip(q,np.roll(q,-1,axis=0)):
        da,d_b=(a[axis]-limit)*direction,(b[axis]-limit)*direction
        if da>=0:p.append(a)
        if (da>0 and d_b<0) or (da<0 and d_b>0):
            p.append(a+(b-a)*(da/(da-d_b)))
    return np.array(p)


class Marks:
    def __init__(self,A,deck):
        self.A=A
        self.deck=deck
        self.id=[]
        self.skipped=[]

    def plate(self,p,color,label):
        p=np.asarray(p)
        if len(p)>4:
            # Ring seams only clip to a straight strip. Split the rare
            # five-sided clipped end into one quad and a triangular wedge.
            self.plate(p[:4],color,label)
            self.plate(np.r_[p[[0,3]],[(p[3]+p[4])/2],p[[4]]],color,label)
            return
        if len(p)==3:
            p=np.r_[p,[.5*(p[-1]+p[0])]]
        if len(p)!=4:
            return
        y=self.deck.y(p[:,0],p[:,1])
        if not np.isfinite(y).all():
            raise ValueError((label,p.tolist(),y.tolist()))
        faces=[[j,(j+1)%4,(j+3)%4,(j+2)%4] for j in range(4)]
        a,b,c,d=max(faces,key=lambda ix: p[ix[:2],1].mean()-p[ix[2:],1].mean())
        front=p[[a,b],1].mean()-p[[c,d],1].mean()
        if front<1e-6:
            return
        # Split a triangle at a vertex along a collinear edge only if its
        # native two-triangle frame preserves nonzero ABCD side polygons.
        points=np.c_[p[:,0],y,p[:,1]]
        v=points[[a,b,a,b,c,d,c,d]].copy()
        v[:,1]+=np.tile([.013,.013,-.006,-.006],2)
        if abs(native.volume(v,F))<1.e-8:
            return
        i=self.A.raw(v,label,DECK,color=color)
        self.A.parts[i].set("ignorePhysics","true")
        self.id.append(i)

    def stripe(self,a,b,width,color,label):
        a,b=np.array(a),np.array(b)
        d=b-a
        n=np.array([-d[1],d[0]])*(width*.5/np.linalg.norm(d))
        self.plate(np.array([a-n,a+n,b+n,b-n]),color,label)

    def polyline(self,p,w,color,label,closed=False):
        if not closed:
            for a,b in zip(p,p[1:]):self.stripe(a,b,w,color,label)
            return
        q=np.array(p,float)
        t=np.roll(q,-1,axis=0)-q
        n=np.c_[-t[:,1],t[:,0]]/np.linalg.norm(t,axis=1)[:,None]
        n0=np.roll(n,1,axis=0)
        d=(n+n0)/np.maximum(1+(n*n0).sum(1),.01)[:,None]*w/2
        outside,inside=q+d,q-d
        for j,m in enumerate(np.roll(np.arange(len(p)),-1)):
            self.plate(np.array([inside[j],outside[j],outside[m],inside[m]]),color,label)

    def circle(self,z,x,r,w,n,color,label,clear=0):
        # Offset the sample angle so rings don't cross the solid center
        # stripe at a single shared point.
        a=(np.arange(n)+.5)*(2*np.pi/n)
        v=np.c_[np.cos(a),np.sin(a)]
        p=v*(r+w*.5)+[x,z]
        q=v*(r-w*.5)+[x,z]
        for i,j in enumerate(np.roll(np.arange(n),-1)):
            poly=np.array([p[i],q[i],q[j],p[j]])
            if clear:
                for f in (clip(poly,0,-clear,-1),clip(poly,0,clear,1)):
                    if len(f)>=3:self.plate(f,color,label)
            else:
                self.plate(poly,color,label)

    def dash(self,z,xmin,xmax,span,space,w,label,color,exclude=()):
        for x in np.arange(xmin,xmax,space):
            a,b=x,min(x+span,xmax)
            if b-a<.11:continue
            if any(a<hi and b>lo for lo,hi in exclude):continue
            self.stripe([a,z],[b,z],w,color,label)


def fit_circle(a,x0,z0,s,z_guess,r_guess,red):
    x=x0+(np.arange(a.shape[1])+.5)/s
    z=z0+(np.arange(a.shape[0])+.5)/s
    xx,zz=np.meshgrid(x,z)
    radial=np.hypot(xx,zz-z_guess)
    rgb=a.astype(float)
    if red:
        kind=(rgb[:,:,0]>102)&(rgb[:,:,0]-rgb[:,:,1]>32)
    else:
        kind=(rgb.min(2)>118)&(rgb.max(2)-rgb.min(2)<66)
    hit=kind&(abs(radial-r_guess)<.46)
    uv=np.c_[xx[hit],zz[hit]-z_guess]
    assert len(uv)>100
    coef=np.linalg.lstsq(np.c_[2*uv,np.ones(len(uv))],(uv*uv).sum(1),rcond=None)[0]
    return float(coef[0]),float(z_guess+coef[1]),float(np.sqrt(coef[2]+coef[:2]@coef[:2]))


def fittings(A,deck,obj,t):
    c=obj.components()
    out=[]
    for k in (43,44,45,46,47):
        q=t[c[k]].reshape(-1,3)
        center=(q[:,[0,2]].min(0)+q[:,[0,2]].max(0))*.5
        x,z=center
        rx,rz=np.ptp(q[:,[0,2]],axis=0)*.5
        y=float(deck.y(x,z))
        top=y+float(np.ptp(q[:,1]))*.63
        if not np.isfinite(y):continue
        bed=min(y,float(deck.y(x,z-.99*rz)),float(deck.y(x,z+.99*rz)))
        i=A.round([x,bed-.011,z],[x,top,z],rz,rz*.92,
                  "Low deck fitting",DECK,color="676E70")
        p=A.parts[i].find("data")
        p.set("backWidth",native.fmt(rx*2,7))
        p.set("frontWidth",native.fmt(rx*2*.92,7))
        out.append(i)
    return out


def add_markings(A,tree,old,objects,t):
    ship=tree.find("ship")
    gs=groups(ship)
    deck=Decks([native.mesh(old[i])[0][F[8:10]] for k in ("Main deck","Flight deck","Raised deck") for i in ids(gs[k])])
    m=Marks(A,deck)
    uv=objects[5]
    components=uv.components()
    selected=np.concatenate([components[i] for i in (0,3,5,7)])
    rgb,_,(x0,z0,s)=projected_deck(uv,selected,texture("usn_cgn_alaska_deck_tx.jpg"),scale=13.)
    flight=fit_circle(rgb,x0,z0,s,-47.85,5.0,False)
    red_aft=fit_circle(rgb,x0,z0,s,-85.55,5.55,True)
    red_bow=fit_circle(rgb,x0,z0,s,48.7,5.5,True)
    white=ACCENT
    outline=[(-8.45,-59.72),(-10.92,-56.66),(-11.045,-35.84),
             (11.045,-35.84),(10.92,-56.66),(8.45,-59.72)]
    m.polyline(outline,.31,white,"Flight deck perimeter",closed=True)
    m.stripe([0,-59.55],[0,-36.01],.28,white,"Flight deck centerline")
    x,z,r=flight
    m.circle(z,x,r,.31,24,white,"Flight deck landing circle",clear=.141)
    m.dash(-56.44,-10.55,10.55,.65,1.26,.24,"Flight deck approach dashes",white,exclude=[(-.175,.175)])
    m.dash(z,-10.55,10.55,.64,1.26,.235,"Flight deck landing dashes",white,
           exclude=[(-.19,.19),(-r-.27,-r+.27),(r-.27,r+.27)])

    for zp,half,ax in [(-100.73,2.87,4.48),(36.63,3.16,2.95)]:
        m.polyline([(-ax,zp-half),(-ax,zp+half),(ax,zp+half),(ax,zp-half)],.28,white,"Deck working zone box",closed=True)
        limit=8.8 if zp<0 else 6.82
        m.dash(zp,-limit,limit,.62,1.18,.205,"Deck working zone dashes",white,
               exclude=[(-ax-.17,-ax+.17),(ax-.17,ax+.17)])

    for coords in [red_aft,red_bow]:
        x,z,r=coords
        m.circle(z,x,r,.178,24,WARNING,"Launcher safety circle")
    m.dash(77.74,-7.45,7.45,.70,1.05,.168,"Foredeck warning stripe",WARNING)
    fit=fittings(A,deck,objects[2],t)
    c=Counter(A.new[i]["label"] for i in m.id)
    return dict(parts=len(m.id),ids=m.id,by_type=c,marked_circles=[flight,red_aft,red_bow],
                fittings=fit,source_obj=uv.name)
