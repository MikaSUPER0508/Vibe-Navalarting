
# A localized replacement of the long foundation of the deleted fins.
# The trim envelope ends at the original adjacent frames and above the top
# of the flange. The exterior elsewhere is copied from the installed hull.
from refit_v21 import *

ZA,ZB,YTOP=-64.2285,-58.4985,.55
PROFILES=[
  (ZA,-.56,.39),(-63.8985,-.47,.33),(-62.5,-.60,.28),
  (-61.6245,-.70,.24),(-60.7125,-.81,.21),
  (-59.493,-1.005,.16),(ZB,-1.07,.16),
]

def simplify_line(q, tolerance):
    q=np.array(q)
    while len(q)>2:
        a=q[:-2];b=q[1:-1];c=q[2:]
        v=c-a
        length=np.maximum(np.linalg.norm(v,axis=1),1e-9)
        dist=np.linalg.norm(np.cross(v,b-a),axis=1)/length
        k=int(dist.argmin())
        if dist[k]>tolerance:
            break
        q=np.delete(q,k+1,axis=0)
    return q

def profile(t,z,axes,near=None):
    iz=axes
    p=A.section_lines(t,iz,z).reshape(-1,3)
    p=p[p[:,0]>=-1.e-7]
    if not len(p):
        return p
    e=exterior(p[:,1:],t,1)
    p=p[np.isfinite(e)&(abs(p[:,0]-e)<.00006)]
    if near is not None:
        ax,l,h=near
        p=p[(p[:,ax]>=l-1.e-6)&(p[:,ax]<=h+1.e-6)]
    sa=1 if iz==2 else 2
    order=np.argsort(p[:,sa])
    p=p[order]
    if len(p):
        p=p[np.r_[True,np.diff(p[:,sa])>.000003]]
    return p

def preserve_windows(s,i,touch):
    p=s.parts[i];v,f=R.geom(p)
    g='Stern Hull'
    start=v.min(0);end=v.max(0)
    nearby=[[(2,ZA,-1)],[(2,ZB,1)],[(2,ZA,1),(2,ZB,-1),(1,YTOP,1)]]
    col=p.find('color').get('hex')
    local=(np.ptp(v[:,0])>0.025 and min(v[:,0])<-.003 and max(v[:,0])>.003 and
           np.linalg.norm(v[:,None]-v[None]*M,axis=2).min(1).max()<.0011)
    normals=B.unit(B.normal(v[f]))
    if local:
        candidates=[(k,True) for k in range(len(f)) if normals[k,0]>.045]
    else:
        indices,_,depth=Q.outer_faces(v,f)
        candidates=[(k,False) for k in range(len(f)) if any(np.array_equal(f[k],ff) for ff in indices)]
    made=[]
    if not candidates:
        raise ValueError(('Missing preserved stern faces',i))
    for planes in nearby:
        for index,shared in candidates:
            tri=v[f[index]]
            for poly in Q.faces(Q.clip(tri,planes)):
                if A.H.area(poly)<.000001:
                    continue
                if shared and poly[:,0].min()>1.e-6:
                    back=poly*M
                else:
                    back=poly.copy()
                    direction=normals[index]
                    back-=direction*.017
                    for j,y,_ in planes:
                        mask=np.abs(poly[:,j]-y)<1.e-6
                        back[mask,j]=y
                made.extend(Q.plate(s,poly,back,g,col,
                            'Keep the surrounding original hull outside the removed foundation',p))
    return made

def replace_foundation(s):
    g='Stern Hull'
    selected=list(s.groups[g])
    t=triangles_for(s.parts,selected)
    t=t[(t[:,:,2].max(1)>=ZA-.002)&(t[:,:,2].min(1)<=ZB+.002)]
    # Measure the original keel and the original hull immediately outside
    # the two end cuts. Use the installed waterline as the upper paint seam.
    def floor(z):
        val=exterior(np.array([[.00002,z]]),t[:,:,[1,0,2]],-1.)[0]
        return -val
    def breadth(y,z):
        y=np.asarray(y)
        return exterior(np.c_[y.ravel(),np.full(y.size,z)],t,1).reshape(y.shape)
    top=profile(t, YTOP,1,(2,ZA+1.e-5,ZB-1.e-5))
    tipz=np.r_[ZA,top[:,2],ZB]
    topw=np.r_[breadth([YTOP],ZA-1.e-6)[0],top[:,0],breadth([YTOP],ZB+1.e-6)[0]]
    line=simplify_line(np.c_[topw,np.full(len(tipz),YTOP),tipz],.00035)
    stations=np.array(sorted(set(np.r_[np.array(PROFILES)[:,0],line[:,2].round(6)])))
    stations=stations[np.r_[True,np.diff(stations)>.010]]
    if stations[-1]<ZB-1.e-6:
        stations=np.r_[stations,ZB]
    ends=[]
    upper=[]
    for z in (ZA-.000002,ZB+.000002):
        y0=floor(z)
        p=profile(t,z,2,(1,y0+1.e-5,.125-1.e-5))
        pp=np.r_[[[breadth([y0+2e-7],z)[0],y0,z]],p,[[breadth([.125],z)[0],.125,z]]]
        pp=simplify_line(pp,.00035)
        ends.extend((pp[1:-1,1]-y0)/(.125-y0))
        for yl,yh in ((.125,.252),(.252,.319),(.319,YTOP)):
            p=profile(t,z,2,(1,yl+1.e-5,yh-1.e-5))
            pp=np.r_[[[breadth([yl],z)[0],yl,z]],p,[[breadth([yh],z)[0],yh,z]]]
            pp=simplify_line(pp,.00035)
            upper.extend(pp[1:-1,1])
    heights=np.unique(np.r_[0.,ends,[.18,.38,.56,.73,.88,1.]].round(7))
    heights=heights[np.r_[True,np.diff(heights)>.0015]]
    if heights[-1]<1.:
        heights=np.r_[heights,1.]
    rings=[]
    for z in stations:
        zq=z if ZA<z<ZB else z+(-1 if z==ZA else 1)*2e-6
        fy=floor(zq)
        if not np.isfinite(fy):
            raise ValueError(('Missing original keel',z))
        top_heights=np.unique(np.r_[upper,.252,.319,YTOP].round(7))
        levels=np.r_[fy+heights*(.125-fy),top_heights]
        w= breadth(levels,zq)
        if not np.isfinite(w[0]):
            w[0]=breadth([levels[0]+1e-6],zq)[0]
        if not np.isfinite(w).all():
            raise ValueError(('Missing side on foundation splice',z,w))
        if ZA<z<ZB:
            knots=np.asarray(PROFILES)
            l,h=[float(np.interp(z,knots[:,0],knots[:,i])) for i in (1,2)]
            inner=(levels>l)&(levels<h)
            xl,xh=breadth([l,h],z)
            a=(levels[inner]-l)/(h-l)
            # One smooth bilge continues between the retained keel-side
            # slope and the intact hull above the former protrusion.
            u0,u1=3.0,1.0
            d=(xh-xl)/(h-l)
            u0,u1=[np.clip(u,.55*d,1.45*d) for u in (u0,u1)]
            fx=(2*a**3-3*a**2+1)*xl+(a**3-2*a**2+a)*(h-l)*u0+(-2*a**3+3*a**2)*xh+(a**3-a**2)*(h-l)*u1
            weight=np.clip(min((z-ZA)/.32,(ZB-z)/.65),0.,1.)
            w[inner]=(1.-weight)*w[inner]+weight*fx
            w[-1]=np.interp(z,line[:,2],line[:,0])
        rings.append(np.c_[w,levels,np.full(len(w),z)])
    removed=[];preserved=[]
    for i in selected:
        v,f=R.geom(s.parts[i])
        if v[:,1].min()>=YTOP-2e-6 or v[:,2].max()<=ZA+2e-4 or v[:,2].min()>=ZB-2e-4:
            continue
        if v[:,1].max()>YTOP+2e-6 or v[:,2].min()<ZA-2e-4 or v[:,2].max()>ZB+2e-4:
            preserved.extend(preserve_windows(s,i,t))
        s.remove(i,'Delete the long protruding foundation and leave a continuous hull')
        removed.append(i)
    new=[]
    def color(y):
        return Q.PAINT[0] if y<Q.LOW else Q.PAINT[1] if y<Q.TOP else Q.PAINT[2] if y<Q.DARK_TOP else HULL
    def chord(fr,k,j):
        a,b=fr[k],fr[j]
        pts=fr[k+1:j]
        if len(pts)==0:
            return 0.
        return np.linalg.norm(np.cross(b-a,pts-a),axis=1).max()/max(np.linalg.norm(b-a),1e-9)
    for a,b in zip(rings,rings[1:]):
        cols=[color(float((x[1]+y[1]+r[1]+q[1])*.25)) for
              x,y,r,q in zip(a,a[1:],b,b[1:])]
        k=0
        while k<len(cols):
            j=k+1
            while j<len(cols) and cols[j]==cols[k] and max(chord(a,k,j+1),chord(b,k,j+1))<.00032:
                j+=1
            new.append(section_part(s,a[[k,j]],b[[k,j]],g,cols[k],
                         'Fair the enclosure after deleting the protruding stern foundation'))
            k=j
    return dict(ids=new,preserved=preserved,removed=removed,frames=np.asarray(rings).tolist())

