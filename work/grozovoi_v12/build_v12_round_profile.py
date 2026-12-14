from base import *
from collections import Counter
from build_v3 import rotation_to_zxy_euler
from build_v8 import clear_collinear_folds

STOCK=np.load(D/'native.npz')
RAW=R.STOCK
RAW['1148']=(STOCK['v1148'],STOCK['f1148'])

def begin():
    R.INPUT=INPUT;R.OUT=OUT;R.MODEL=MODEL
    s=R.Ship();s.next=max(s.next,7000)
    for i,p in s.parts.items():
        color=p.find('color')
        if color.get('hex')=='FFFF00':
            g=next(g for g,ids in s.groups.items() if i in ids)
            color.set('hex',R.DECK if g=='Deck' else R.HULL)
            s.changed[i]='Reset inspection paint'
    return s

def make_frame(center,out):
    n=B.unit(np.array(out))
    u=B.unit(np.array([1.,0,0])-n*n[0])
    v=np.cross(u,n)
    return np.array(center),np.column_stack((u,v,n))

def local(p,frame):
    return (p-frame[0])@frame[1]

def world(p,frame):
    return p@frame[1].T+frame[0]

def unit(v):return B.unit(np.asarray(v))

def native(s,frame,r,length,cap,group,name,hex):
    o,m=frame
    u,v,n=m.T
    rot=np.column_stack((u,n,v))
    assert np.linalg.det(rot)>.999
    p=ET.Element('part',id='1148',instanceId='0',ignorePhysics='true')
    pos=o+n*(cap-length/2)
    for tag,vec in [('position',pos),('rotation',rotation_to_zxy_euler(rot)),('scale',[2*r,length,2*r])]:
        ET.SubElement(p,tag,**{a:N.fmt(val,8) for a,val in zip('xyz',vec)})
    ET.SubElement(p,'color',hex=hex,gloss='0')
    ET.SubElement(p,'armor',value='5')
    i=s.place(p,group,name)
    return i

def clipped(p,n,h,sign):
    if len(p)<3:return np.empty((0,3))
    q=(p@n-h)*sign
    w=[]
    for i in range(len(p)):
        j=(i+1)%len(p)
        if q[i]>=-2e-9:w.append(p[i])
        if q[i]*q[j]<-1e-18:w.append(p[i]+(p[j]-p[i])*(q[i]/(q[i]-q[j])))
    if not w:return np.empty((0,3))
    w=np.array(w)
    keep=np.linalg.norm(w-np.roll(w,1,axis=0),axis=1)>2e-8
    return w[keep]

def subtract(poly, bounds):
    rem=poly
    out=[]
    for n,h,sign in bounds:
        off=clipped(rem,n,h,-sign)
        if area(off)>1e-9:out.append(off)
        rem=clipped(rem,n,h,sign)
        if area(rem)<=1e-9:return out,np.empty((0,3))
    return out,rem

def area(p):
    return np.linalg.norm(np.cross(p,np.roll(p,-1,axis=0)).sum(0))/2 if len(p)>2 else 0.

def original_back(part,v,f):
    rows=np.array(sorted(set(f.ravel())))
    bits=[b for b in (1,2,4) if np.all((rows&b)==(rows[0]&b))]
    if len(bits)!=1:return np.zeros(3)
    return (v[rows^bits[0]]-v[rows]).mean(0)

def plate(s,poly,back,g,color,reason):
    if area(poly)<1e-8:return
    try:
        if len(poly)<=4:
            V10.emit_plate(s,poly,poly+back,g,color,reason)
            return
    except ValueError:
        if len(poly)==3:
            n=unit(B.normal(poly))
            if np.dot(n,back)<0:n=-n
            V10.emit_plate(s,poly,poly+n*.018,g,color,reason)
            return
    for j in range(1,len(poly)-1):
        tri=poly[[0,j,j+1]]
        if area(tri)>1e-8:plate(s,tri,back,g,color,reason)

def candidate(s,i,jobs):
    g,v,f=jobs[i]
    vv,faces=geom(s.parts[i])
    return g,v,f,original_back(s.parts[i],v,f)

def axis_planes(half,depth):
    return [(np.eye(3)[k],sg*b,-sg) for k,b in enumerate(half) for sg in (-1,1)]+[
        (np.array([0,0,1]),depth[0],1),(np.array([0,0,1]),depth[1],-1)]

def rindex(frac,r):
    step=2*np.pi/24
    delta=frac%step-step/2
    return r*np.cos(step/2)/np.cos(delta)

def rim_points(s,k,frame,cap):
    v,f=geom(s.parts[k]);uv=local(v,frame)
    ids=(abs(uv[:,2]-cap)<.000005)
    pts=uv[ids]
    ring=pts[np.linalg.norm(pts[:,:2],axis=1)>.49*float(s.parts[k].find('scale').get('x'))]
    theta=np.unique(np.mod(np.arctan2(ring[:,1],ring[:,0]),2*np.pi).round(8))
    # Collapse the 2-pi duplicate produced by float rounding.
    theta=theta[np.r_[True,np.diff(theta)>1e-6]]
    if theta[-1]-theta[0]>2*np.pi-1e-6:theta=theta[:-1]
    assert len(theta)==24,theta
    return theta

def patch_hole(s,jobs,frame,half,depth,radius,length,cap,allowed,group,name,col):
    sides=axis_planes(half,depth)
    flared=group=='Anchor Recesses'
    if flared:
        # Clip the old pockets on a round footprint, following the shell at its edge.
        outer_angles=(np.arange(12)+.5)*(2*np.pi/12)
        outer_dirs=np.c_[np.cos(outer_angles),np.sin(outer_angles)]
        outer_radius=.349*np.cos(np.pi/12)
        sides=[(np.r_[n,0.],outer_radius,-1) for n in outer_dirs]+sides[-2:]
    source=[]
    touched=[]
    bound=[]
    for i in sorted(jobs):
        if i not in s.parts:continue
        g,v,ff=jobs[i]
        if g not in allowed:continue
        q=local(v[ff],frame)
        if not np.any(np.all((q.min(1)<[half[0]+1e-7,half[1]+1e-7,depth[1]])&
                            (q.max(1)>[-half[0]-1e-7,-half[1]-1e-7,depth[0]]),axis=1)):
            continue
        cf=[subtract(tri,sides) for tri in q]
        if not any(len(c) for _,c in cf):continue
        for tri,(out,c) in zip(q,cf):
            if len(c):
                for vertex in c:
                    joined=np.min(abs(vertex[:2]@outer_dirs.T-outer_radius)) if flared else np.min(abs(abs(vertex[:2])-half))
                    if joined<2e-7:
                        bound.append(vertex)
                source.append(tri)
        touched.append((i,g,v,ff,cf))
    if not touched:raise ValueError(('Unmatched opening',name))
    source=np.array(source)
    surf=source[:,:,[2,0,1]]
    wall_ids=[]
    for i,g,v,ff,cf in touched:
        q=s.parts[i]
        back=original_back(q,v,ff)
        color=q.find('color').get('hex')
        s.remove(i,'Remove overlapping original lining at '+name)
        for out,cut in cf:
            for poly in out:
                plate(s,world(poly,frame),back,g,color,'Preserve reference outer face at '+name)

    pid=native(s,frame,radius,length,cap,group,name,col)
    circle=rim_points(s,pid,frame,cap)
    corners=np.array([[x,y] for x in (-half[0],half[0]) for y in (-half[1],half[1])])
    if flared:
        a=np.arange(12)*(2*np.pi/12)
        corners=.349*np.c_[np.cos(a),np.sin(a)]
    pts=np.r_[corners,np.array(bound)[:,:2]] if bound else corners
    angles=np.unique(np.r_[circle,np.mod(np.arctan2(pts[:,1],pts[:,0]),2*np.pi)].round(8))
    angles=angles[np.r_[True,np.diff(angles)>7e-5]]
    if angles[-1]-angles[0]>2*np.pi-7e-5:angles=angles[:-1]
    v=np.c_[np.cos(angles),np.sin(angles)]
    d=np.min(np.divide(half,abs(v),out=np.full_like(v,1e8),where=abs(v)>1e-8),axis=1)
    if flared:d=outer_radius/(v@outer_dirs.T).max(axis=1)
    outer=v*d[:,None]
    z=exterior(outer,surf,1.)
    # At the localized shoulder the cut curve may be hidden precisely behind
    # a coplanar triangle, so select the existing line segment at each endpoint.
    if not np.isfinite(z).all():
        if not bound:raise ValueError(('No perimeter',name))
        bp=np.array(bound)
        miss=~np.isfinite(z)
        bx=np.linalg.norm(outer[miss,None]-bp[None,:,:2],axis=2).argmin(1)
        z[miss]=bp[bx,2]
    if flared:
        z=np.clip(z,-.26,.24)
    ringrad=rindex(np.mod(angles-circle[0],2*np.pi),radius)
    a=np.c_[v*ringrad[:,None],np.full(len(v),cap)]
    b=np.c_[outer,z]
    for j in range(len(v)):
        k=(j+1)%len(v)
        q=world(np.array([b[j],b[k],a[k],a[j]]),frame)
        plate(s,q,-frame[1][:,2]*.055,group,R.DECK if group=='Deck' else R.HULL,'Shared cylinder rim and host plating')
    return {'pipe':pid,'radius':radius,'length':length,'removed':len(touched),'edge_nodes':len(v),
            'wall_perimeter':world(b,frame).tolist(),'pipe_perimeter':world(a,frame).tolist()}

def preclear(s,jobs):
    d=[]
    for i,(g,v,f) in jobs.items():
        q=v[f]; lo,hi=q.min((0,1)),q.max((0,1))
        a=abs(q[:,:,0])
        if g in ('Anchor Recesses','Bow Hull') and lo[1]<4.46 and hi[1]>5.32 and \
            lo[2]>58.80 and hi[2]<61.78 and a.min()>.91 and a.max()<2.55:
            d.append(i)
    for i in d:s.remove(i,'Remove fragmented continuity lining before rebuilding chain mouths')
    return d

def holes(s,jobs):
    report={'previous_tunnel_panels':preclear(s,jobs)}
    for sg in (-1,1):
        frame=make_frame([sg*1.975,5.486,59.553],[-sg*.05,1,-.071])
        report[f'deck_{sg}']=patch_hole(s,jobs,frame,np.array([.58,.835]),[-.42,.16],.364,.55,.009,
            {'Deck','Anchor Recesses','Bow Hull'},'Deck','1148 foredeck chain inlet','65747B')
        frame=make_frame([sg*1.486,4.199,61.392],[-sg*.169,-.505,.847])
        report[f'hawse_{sg}']=patch_hole(s,jobs,frame,np.array([.411,.373]),[-.37,.26],.296,.49,.032,
            {'Bow Hull','Anchor Recesses'},'Anchor Recesses','1148 outboard hawse outlet','63727A')
    frame=make_frame([0,1.787,-65.688],[0,-.434,-.901])
    report['stern']=patch_hole(s,jobs,frame,np.array([.535,.708]),[-.37,.24],.346,.47,.028,
        {'Stern Hull'},'Stern Hull','1148 counter-stern outlet','63727A')
    return report

if __name__=='__main__':
    from railings import rails
    _,_,jobs=load_surfaces()
    s=begin()
    print('located',len(jobs),flush=True)
    s.details['cylinders']=holes(s,jobs)
    s.details['edge_strips']=rails(s)
    clear_collinear_folds(s)
    s.finish()
    root=ET.parse(MODEL)
    root.find('ship').set('description','Grozovoi V12 | Stock cylindrical hawse openings and single-layer deck-edge fascias')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    (D/'first.json').write_text(json.dumps(dict(details=s.details,updated=s.changed,removed=s.removed,
        added=s.added,sha=R.digest(MODEL)),indent=2),encoding='utf8')
    print(MODEL,len(s.parts),flush=True)





