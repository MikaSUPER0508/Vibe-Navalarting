from fair_v23 import A,B,Q,R,V,cat,exterior,profile,simplify_line
import numpy as np

Y0,Y1=2.67,3.9255
Z0=63.02
TILT=.14
STEM=65.951-TILT*Y0
FWD=np.array([0.,-TILT,1.])
CUTS=[(np.array([0.,1.,0.]),Y0),(np.array([0.,-1.,0.]),-Y1),
      (np.array([0.,0.,1.]),Z0),(-FWD,-STEM)]

def stop(y):
    return STEM+TILT*y

M=Q.MIRROR
HULL_GROUP="Bow Hull"

def transplant(s,i,v,f,symmetric):
    depth=None
    if not symmetric:
        fs,bit,depth=Q.outer_faces(v,f)
    else:
        n=B.normal(v[f])
        fs=f[n[:,0]>1.e-8]
    all_out=[];inside_area=0.
    for idx in fs:
        p=v[idx]
        rest=p
        # Cover each outside region with whichever original planar flank
        # passed it.  No other facet of the original part becomes an overlay.
        for n,h in CUTS:
            outer=A.H.clipped(rest,n,h,-1)
            all_out.extend(Q.faces(outer))
            rest=A.H.clipped(rest,n,h,1)
            if len(rest)<3:
                break
        if len(rest)>=3:
            inside_area+=R.area(rest[:,1:])
    if inside_area<.000001:
        return None
    old=s.parts[i]
    ink=old.find('color').get('hex')
    made=[]
    for face in all_out:
        if R.area(face[:,1:])<2.e-8:
            continue
        back=face*M if symmetric else face+depth
        if not symmetric:
            for n,h in CUTS:
                exact=abs(face@n-h)<.000006
                delta=(back[exact]@n-h)/float(n@n)
                back[exact]-=delta[:,None]*n
        made.extend(Q.plate(s,face,back,HULL_GROUP,ink,
                 'Carry the retained flank exactly up to the fair bow section',old))
    s.remove(i,'Replace the irregular flank ahead of the anchor with shared bow sections')
    return made

def patch(s):
    groups=('Bow Hull','Anchor Recesses')
    t=cat(s.parts,[i for g in groups for i in s.groups[g]])
    def width(y,z):
        y,z=np.broadcast_arrays(y,z)
        return exterior(np.c_[y.ravel(),z.ravel()],t,1.).reshape(y.shape)
    def edge(y,eps):
        z=np.linspace(Z0,stop(y),601)
        r=profile(t,y+eps,1,(2,Z0+1.0e-6,stop(y)-1.0e-6))
        z=np.unique(np.r_[z,r[:,2]])
        x=width(np.full(len(z),y+eps),z)
        assert np.isfinite(x).all()
        return simplify_line(np.c_[x,np.full(len(z),y),z],.00036)
    down,up=edge(Y0,-.000002),edge(Y1,.000002)
    def end_profile(front):
        # Rake the sampled plane into a flat slicing coordinate.
        sheared=t.copy()
        if front:
            sheared[:,:,2]-=TILT*sheared[:,:,1]
        bound=(STEM+.000002) if front else (Z0-.000002)
        q=A.section_lines(sheared,2,bound).reshape(-1,3)
        y=np.unique(np.r_[np.linspace(Y0,Y1,601),q[(q[:,0]>0)&(q[:,1]>Y0)&(q[:,1]<Y1),1]])
        z=stop(y)+.000002 if front else np.full(len(y),Z0-.000002)
        x=width(y,z)
        assert np.isfinite(x).all()
        return simplify_line(np.c_[x,y,z],.00036)
    ca,cf=end_profile(False),end_profile(True)
    sides=[down,up,ca,cf]
    print('bow boundaries',*[len(r) for r in sides],flush=True)
    # Fit within the four existing edge profiles, using a smooth correction
    # that falls to zero on the entire boundary.
    def base(y,u):
        q=(y-Y0)/(Y1-Y0)
        d=np.interp(Z0+u*(stop(Y0)-Z0),down[:,2],down[:,0])
        g=np.interp(Z0+u*(stop(Y1)-Z0),up[:,2],up[:,0])
        a=np.interp(y,ca[:,1],ca[:,0]); f=np.interp(y,cf[:,1],cf[:,0])
        bilinear=(1-q)*((1-u)*ca[0,0]+u*cf[0,0])+q*((1-u)*ca[-1,0]+u*cf[-1,0])
        return (1-q)*d+q*g+(1-u)*a+u*f-bilinear
    def columns(y,u):
        q=(y-Y0)/(Y1-Y0)
        envelope=q*(1-q)*u*(1-u)
        return np.stack([envelope,envelope*(2*q-1),envelope*(2*u-1)],axis=-1)
    x,u=np.meshgrid(np.linspace(Y0+.024,Y1-.024,26),np.linspace(.02,.98,29),indexing='ij')
    old=width(x,Z0+u*(stop(x)-Z0))
    goal=np.linalg.lstsq(columns(x,u).reshape(-1,3),(old-base(x,u)).ravel(),rcond=None)[0]
    # Clip the original flank once, and retain its exterior beyond the new patch.
    replaced=[]
    retained=[]
    for group in groups:
        for i in list(s.groups[group]):
            v,f=R.geom(s.parts[i])
            if (v[:,1].max()<=Y0+.000006 or v[:,1].min()>=Y1-.000006 or
                v[:,2].max()<=Z0+.000005 or (v@FWD).min()>=STEM-.000006):
                continue
            if s.parts[i].get('id')!='701':
                continue
            symmetric=Q.wide(v) and np.linalg.norm(v[:,None]-v[None]*Q.MIRROR,axis=2).min(1).max()<.001
            made=transplant(s,i,v,f,symmetric)
            if made is not None:
                replaced.append(i)
                retained.extend(made)
    ys=np.sort(np.r_[ca[:,1],cf[:,1]])
    ys=ys[np.r_[True,np.diff(ys)>.0005]]
    ys[0],ys[-1]=Y0,Y1
    regular=np.array([0.,.34,.66,1.])
    result=[]
    for j,(a,b) in enumerate(zip(ys,ys[1:])):
        boundary=down if j==0 else up if j==len(ys)-2 else None
        us=regular
        if boundary is not None:
            extras=(boundary[:,2]-Z0)/np.ptp(boundary[:,2])
            us=np.sort(np.r_[regular,extras[1:-1]])
            us=us[np.r_[True,np.diff(us)>.00035]]
        def row(y):
            value=base(y,regular)+columns(y,regular)@goal
            x=np.interp(us,regular,value)
            if y==Y0 or y==Y1:
                edge=down if y==Y0 else up
                x=np.interp(Z0+us*(stop(y)-Z0),edge[:,2],edge[:,0])
            return np.c_[x,np.full(len(us),y),Z0+us*(stop(y)-Z0)]
        l,h=row(a),row(b)
        for k in range(len(us)-1):
            result.append(V.L.section_part(s,[l[k],h[k]],[l[k+1],h[k+1]],'Bow Hull','788994',
                            'Continuous two-sided section forward of the anchor recess'))
    print('bow patch',len(result),len(retained),len(replaced),flush=True)
    return {'new':result,'retained':retained,'replaced':replaced}


