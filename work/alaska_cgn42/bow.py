from model import DECK, D, basis, ids, native, normals, np, points, unit, world, xml_xyz
from build_v37 import geometry


def skin(b):
    face=[]
    for i in ids(b.groups['Topsides']):
        t=b.mesh[i]
        face.extend(t[t[...,2].max(1)>84])
    return np.array(face)


def outer_face(tri,side,y,z):
    base=tri[:,0];first=tri[:,1]-base;second=tri[:,2]-base
    a=y-base[:,1];c=z-base[:,2]
    denom=first[:,1]*second[:,2]-first[:,2]*second[:,1]
    ok=abs(denom)>1e-9;denom=np.where(ok,denom,1)
    w=(a*second[:,2]-c*second[:,1])/denom
    v=(first[:,1]*c-first[:,2]*a)/denom
    ok&=(w>=-1e-6)&(v>=-1e-6)&(w+v<=1+1e-6)
    x=base[:,0]+w*first[:,0]+v*second[:,0]
    if not ok.any():raise ValueError(f'No outer bow skin at Y={y:.3f} Z={z:.3f}')
    i=int(np.argmax(np.where(ok,side*x,-np.inf)))
    return np.array([x[i],y,z])


def tangent(tri,side,y,z,dh,dz):
    probes=np.array([outer_face(tri,side,y+j*dh,z+k*dz) for j in (-1,0,1) for k in (-1,0,1)])
    form=np.c_[np.ones(len(probes)),probes[:,1]-y,probes[:,2]-z]
    x,dy,dz=np.linalg.lstsq(form,probes[:,0],rcond=None)[0]
    return np.array([x,y,z]), unit(np.array([side,-dy*side,-dz*side]))


def placed_digit(b,t,side,code,center,face_frame,scale,layer,sample):
    # Fit each independent original glyph tightly against the fairing.
    loc=center.copy();v=b.local[code];n=face_frame[:,2]
    # Stock numerals read from local -Z. Two axis flips give a proper rotation.
    frame=face_frame*np.array([-1,1,-1])
    if layer=='shadow':
        lower=v[v[:,2]>v[:,2].max()-.001]
        w=lower*scale@frame.T+loc
        surf=np.array([outer_face(t,side,q[1],q[2]) for q in w])
        error=(w-surf)@n
        loc+=n*(.005-np.quantile(error,.025))
    if sample is not None:
        b.transform(sample,loc,frame,scale,'Mount the supplied hull-number template on the bow')
        b.changed[sample].set('ignorePhysics','true');i=sample
    else:
        color='000000' if layer=='shadow' else 'E2E2E2'
        i=b.stock_part(code,'Native bow identifier 42',loc,scale,frame,color=color,group='Topsides',
                       source=['native numeral',code,'1161 sample'])
    b.details['numbers'].append(dict(id=i,side=side,code=code,layer=layer,normal=n.tolist()))
    return loc


def bow_marks(b):
    t=skin(b)
    samples=(1614,1657);black,white=(b.old[i] for i in samples)
    assert black.get('id')==white.get('id')=='1161'
    sc=xml_xyz(black.find('scale'));offset=xml_xyz(white.find('position'))-xml_xyz(black.find('position'))
    objs,src,*_=geometry();o=objs[20];tri=o.vertices[o.faces]
    for side,s in ((1,0),(-1,1)):
        ref=tri[o.components()[s]];lo,hi=ref.min((0,1)),ref.max((0,1));zmid=(lo[2]+hi[2])*.5
        yc=7.60
        _,n=tangent(t,side,yc+1.3,zmid,.88,1.55);direction=basis(n)[:,0]
        spacing=2.14
        for j,code in enumerate((1161,1159)):
            z=zmid+(j-.5)*spacing*direction[2];y=yc
            center,n=tangent(t,side,y+1.25,z,1.12,.92);frame=basis(n)
            loc=center-frame[:,1]*1.25
            preserve=side==1 and j==0
            back=placed_digit(b,t,side,code,loc,frame,sc,'shadow',samples[0] if preserve else None)
            placed_digit(b,t,side,code,back+frame@offset,frame,sc,'face',samples[1] if preserve else None)
    b.evidence['source']=src


def anchors(b):
    t=skin(b);kit=1549
    for side in (-1,1):
        panel,n=tangent(t,side,8.05,97.15,1.04,.93)
        f=basis(n);frame=f[:,[2,1,0]]*np.array([1,1,-1]);size=np.array([.58,3.13,1.93])
        q0=(b.lo[kit]+b.hi[kit])/2
        scl=size/(b.hi[kit]-b.lo[kit]);at=panel+n*.115
        i=b.stock_part(kit,'Stock external bow anchor',at-frame@(q0*scl),scl,frame,color='454A4D',group='Topsides',
                       source=['bow alongside chain lead',97.15])
        b.details['anchors'].append(dict(id=i,side=side,face=panel.tolist(),outward=n.tolist()))


def vents(b):
    color='74787A'
    for i,p in b.old.items():
        if p.get('id')=='54':
            b.recolor(i,color,'Paint original exhaust grille neutral gray')
            b.details['vents'].append(i)
