
from survey_v22 import *
from verify_v19 import mesh as cat
from validate_v8 import exterior
from foundation_v21 import profile,simplify_line

ZA,ZB,YTOP=-64.5045,-53.75,Q.LOW
MAIN=np.array([ZA,-63.8985,-62.5,-60.7125,-58.4985,-55.5,ZB])
M=Q.MIRROR

def preserved(s,i,v,f):
    original=s.parts[i]
    col=original.find('color').get('hex')
    group='Stern Hull'
    normals=B.unit(B.normal(v[f]))
    symmetric=Q.wide(v) and np.linalg.norm(v[:,None]-v[None]*M,axis=2).min(1).max()<.001
    if symmetric:
        indices=f[normals[:,0]>.042]
    else:
        indices,_,_=Q.outer_faces(v,f)
    wings=[[(2,ZA,-1)],[(2,ZB,1)],[(2,ZA,1),(2,ZB,-1),(1,YTOP,1)]]
    new=[]
    for planes in wings:
        for tri in indices:
            for q in Q.faces(Q.clip(v[tri],planes)):
                if A.H.area(q)<.000002:
                    continue
                if symmetric and q[:,0].min()>.00003:
                    back=q*M
                else:
                    th=B.unit(B.normal(v[tri]))*.018
                    back=q-th
                    for ax,cut,_ in planes:
                        match=abs(q[:,ax]-cut)<.000001
                        back[match,ax]=cut
                new.extend(Q.plate(s,q,back,group,col,
                            'Keep the adjacent hull at the trim limit of the red and green work',original))
    return new

def refit_keel(s):
    g='Stern Hull'
    target=list(s.groups[g])
    t=cat(s.parts,target)
    t=t[(t[:,:,2].max(1)>=ZA-.001)&(t[:,:,2].min(1)<=ZB+.001)]
    center=t[:,:,[1,0,2]]
    def lower(z):
        return -exterior(np.array([[.00002,z]]),center,-1.)[0]
    def cut(z):
        local=t[(t[:,:,2].min(1)<=z+1e-8)&(t[:,:,2].max(1)>=z-1e-8)]
        def breadth(ys,sign=1):
            return exterior(np.c_[ys,np.full(len(ys),z)],local,sign)
        floor=lower(z)
        return floor,breadth,local
    plans=[]
    for z in (ZA-2e-6,ZB+2e-6):
        floor,ws,local=cut(z)
        # Get the exact kink elevations on the retained end section.  A dense
        # trace keeps the coarse model seated on the original neighboring cell.
        sample=np.linspace(floor+4e-7,YTOP,2201)
        line=A.section_lines(local,2,z).reshape(-1,3)
        y=np.unique(np.r_[sample,line[(line[:,0]>0)&(line[:,1]>floor)&(line[:,1]<YTOP),1]])
        x=ws(y)
        usable=np.isfinite(x)
        pts=np.c_[x[usable],y[usable],np.full(np.count_nonzero(usable),z)]
        pts=simplify_line(pts,.00043)
        pp=(pts[:,1]-pts[0,1])/(YTOP-pts[0,1])
        pp[0],pp[-1]=0.,1.
        plans.append(pp)
    nz=max(len(d) for d in plans)
    if nz<7:
        nz=7
    if nz>20:
        raise ValueError(('Too many significant corners on the two joining sections',nz))
    def fill(levels,num):
        out=list(levels)
        while len(out)<num:
            k=int(np.argmax(np.diff(out)))
            out.insert(k+1,.5*(out[k]+out[k+1]))
        return np.asarray(out)
    rear,fore=[fill(path,nz) for path in plans]
    rim=profile(t,YTOP+.000002,1,(2,ZA+1e-5,ZB-1e-5))
    endpoints=[]
    for z in (ZA,ZB):
        _,width,_=cut(z+(-2e-6 if z==ZA else 2e-6))
        endpoints.append([width([YTOP])[0],YTOP,z])
    rim=np.r_[[endpoints[0]],rim,[endpoints[1]]]
    rim=simplify_line(rim,.00035)
    # Above the hull, the original pale waterline band remains a fixed datum.
    # The extra knots of that paint seam occur only in the upper one course.
    rows=[]
    for z in MAIN:
        zt=z+(-2e-6 if z==ZA else 2e-6 if z==ZB else 0.)
        floor,ws,_=cut(zt)
        blend=(z-ZA)/(ZB-ZA)
        f=(1-blend)*rear+blend*fore
        y=floor+(YTOP-floor)*f
        y[0]+=8.e-7
        x=ws(y)
        if not np.isfinite(x[0]):
            x[0]=ws([y[0]+.000005])[0]
        if not np.isfinite(x).all():
            raise ValueError(('The proposed frame lacks an original side',z,x))
        x[-1]=np.interp(z,rim[:,2],rim[:,0])
        rows.append(np.c_[x,y,np.full(len(y),z)])
    gone=[];stays=[];border_sources={}
    for i in target:
        v,f=R.geom(s.parts[i])
        if i in (11677,12518):
            # These are the adjoining centerline return. Their visible stop
            # is ZA. Only the hidden backing overlaps the repair by 15 mm.
            continue
        if v[:,2].max()<=ZA+.000005 or v[:,2].min()>=ZB-.000005 or v[:,1].min()>=YTOP-.000020:
            continue
        if v[:,2].min()<ZA-.000005 or v[:,2].max()>ZB+.000005 or v[:,1].max()>YTOP+.000002:
            built=preserved(s,i,v,f)
            stays.extend(built)
            border_sources[i]=built
        s.remove(i,'Remove the crowded bow-to-stern sequence of narrow lower-hull cells')
        gone.append(i)
    col=Q.PAINT[0]
    new=[]
    # Merge an entire height course wherever its original contour remains
    # straight on both of the shared end sections.
    def departure(sec,k,j):
        if j==k+1:
            return 0.
        a,b=sec[k],sec[j]
        pts=sec[k+1:j]-a
        n=np.linalg.norm(np.cross(pts,b-a),axis=1)/max(np.linalg.norm(b-a),1e-8)
        return n.max()
    for a,b in zip(rows,rows[1:]):
        k=0
        while k<len(a)-2:
            j=k+1
            while j<len(a)-2 and max(departure(a,k,j+1),departure(b,k,j+1))<.00042:
                j+=1
            new.append(L.section_part(s,a[[k,j]],b[[k,j]],g,col,
                       'Replace narrow marked pieces with a long transverse lower-hull band'))
            k=j
        z0,z1=a[0,2],b[0,2]
        spans=np.r_[z0,rim[(rim[:,2]>z0+.0002)&(rim[:,2]<z1-.0002),2],z1]
        def side(z):
            frac=(z-z0)/(z1-z0)
            bottom=(1-frac)*a[-2]+frac*b[-2]
            top=np.array([np.interp(z,rim[:,2],rim[:,0]),YTOP,z])
            return np.array([bottom,top])
        for x,y in zip(spans,spans[1:]):
            new.append(L.section_part(s,side(x),side(y),g,col,
                       'Carry the long lower bands to the continuous paint boundary'))
    marker=set(marks['FF0000']+marks['00FF00'])
    return dict(new=new,border=stays,border_sources=border_sources,removed=gone,marked_old=len(marker),marked_removed=len(marker&set(gone)),
                frames=np.asarray(rows).tolist())

