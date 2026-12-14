
from survey_v23 import *
from verify_v19 import mesh as cat
from validate_v8 import exterior
from foundation_v21 import profile,simplify_line
from decks_v22 import BOW_FRAMES

ENTRY=55.47
LOW,HIGH=.319,2.67
M=Q.MIRROR
GROUP='Bow Hull'
HULL=S.HULL
NEXT_YZ=np.array([0.,-(66.54745-65.25517)/(HIGH-LOW),1.])
BOUND=65.25517+NEXT_YZ[1]*LOW
CUTS=[
    (np.array([0.,1.,0.]),LOW),
    (np.array([0.,-1.,0.]),-HIGH),
    (np.array([0.,0.,1.]),ENTRY),
    (-NEXT_YZ,-BOUND),
]
def stop(y):
    return BOUND-NEXT_YZ[1]*y

def transplant(s,i,v,f,tris,symmetric):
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
        made.extend(Q.plate(s,face,back,GROUP,ink,
                 'Carry the retained flank exactly up to the fair bow section',old))
    s.remove(i,'Replace the marked irregular lower flank with regular transverse courses')
    return made

def smooth(t):
    def width(y,z):
        y,z=np.broadcast_arrays(y,z)
        return exterior(np.c_[y.ravel(),z.ravel()],t,1.).reshape(y.shape)
    def edge(y,eps):
        # True line on the neighboring piece; include the few significant
        # bends and give only the adjoining course those extra nodes.
        yq=y+eps
        end=stop(y)
        raw=profile(t,yq,1,(2,ENTRY+.00001,end-.00001))
        xx=width(yq,np.array([ENTRY+.000003,end-.000003]))
        a=np.r_[[[xx[0],y,ENTRY]],raw,[[xx[1],y,end]]]
        return simplify_line(a,.00029)
    ymin=LOW
    zq=ENTRY-.000005
    t0=t[(t[:,:,2].min(1)<=zq)&(t[:,:,2].max(1)>=zq)]
    data=A.section_lines(t0,2,zq).reshape(-1,3)
    ys=np.unique(np.r_[np.linspace(LOW,HIGH,601),data[(data[:,0]>=0)&(data[:,1]>LOW)&(data[:,1]<HIGH),1]])
    pts=np.c_[width(ys,np.full(len(ys),zq)),ys,np.full(len(ys),ENTRY)]
    pts=simplify_line(pts,.0003)
    yvals=pts[:,1]
    # Extra levels are only used on the broad face with a clear change in curvature.
    yvals=np.unique(np.r_[yvals,[1.22,2.14]])
    e0,e1=edge(LOW,-.0000015),edge(HIGH,.0000015)
    s0=np.linspace(.01,.99,61)
    h=np.c_[s0*(1-s0),s0*(1-s0)*(2*s0-1)]
    u=np.array([0.,.23,.47,.69,.86,1.])
    rows=[]
    for y in yvals:
        end=stop(y)
        z=ENTRY+(end-ENTRY)*u
        x1=float(width(y,end-.000001))
        x0=float(width(y,zq))
        xx=width(y,ENTRY+(end-ENTRY)*s0)
        base=x0+(x1-x0)*s0
        coef=np.linalg.lstsq(h,xx-base,rcond=None)[0]
        x=x0+(x1-x0)*u+u*(1-u)*(coef[0]+coef[1]*(2*u-1))
        # Preserve the joining profiles on both the waterline and anchor side.
        if y==LOW:
            x=np.interp(z,e0[:,2],e0[:,0])
        if y==HIGH:
            x=np.interp(z,e1[:,2],e1[:,0])
        rows.append(np.c_[x,np.full(len(u),y),z])
    return np.array(rows),u,e0,e1

def lower_bow(s):
    t=cat(s.parts,s.groups[GROUP])
    rows,u,e0,e1=smooth(t)
    removed=[];outside=[]
    for i in list(s.groups[GROUP]):
        v,f=R.geom(s.parts[i])
        if (v[:,1].max()<=LOW+.000012 or v[:,1].min()>=HIGH-.000010 or
            v[:,2].max()<=ENTRY+.000008 or (v@NEXT_YZ).min()>=BOUND+.000002):
            continue
        mirror=Q.wide(v) and np.linalg.norm(v[:,None]-v[None]*M,axis=2).min(1).max()<.001
        extra=transplant(s,i,v,f,t,mirror)
        if extra is not None:
            removed.append(i);outside.extend(extra)
    out=[]
    for j,(a,b) in enumerate(zip(rows,rows[1:])):
        ar,br=a,b
        ua=u
        # Align all exterior edge breakpoints on the two existing strips.
        if j==0:
            extras=(e0[:,2]-ENTRY)/(stop(LOW)-ENTRY)
        elif j==len(rows)-2:
            extras=(e1[:,2]-ENTRY)/(stop(HIGH)-ENTRY)
        else:
            extras=np.empty(0)
        ua=np.sort(np.r_[u,extras[(extras>.001)&(extras<.999)]])
        ua=ua[np.r_[True,np.diff(ua)>.00025]]
        def r(row,edge):
            xxx=np.interp(ua,u,row[:,0])
            z=np.interp(ua,u,row[:,2])
            if edge is not None:
                xxx=np.interp(z,edge[:,2],edge[:,0])
            return np.c_[xxx,np.interp(ua,u,row[:,1]),z]
        a=r(a,e0 if j==0 else None)
        b=r(b,e1 if j==len(rows)-2 else None)
        for k in range(len(ua)-1):
            out.append(V.L.section_part(s,[a[k],b[k]],[a[k+1],b[k+1]],GROUP,HULL,
                      'Raked transverse courses with a continuous fair longitudinal bow'))
    return {'new':out,'removed':removed,'preserved_segments':outside,'rows':rows.tolist()}

def fade(a):
    v=np.clip(a,0.,1.)
    return v*v*(3.-2.*v)


def fair_upper(s):
    """Move the shoulder coherently, including the short panels on long edges."""
    h=json.loads((A.D/'Verification.json').read_text('utf8'))
    bow_bores=[d for name,d in h['ducts'].items() if name!='stern']
    fixed_ids={d['id'] for d in bow_bores}
    fixed_ids.update(k for d in bow_bores for a in d['collars'] for k in a['parts'])
    joints=np.concatenate([np.array(e['surface_rim']) for d in bow_bores for e in d['collars']])
    keys=[i for g in (GROUP,'Anchor Recesses') for i in s.groups[g]]
    original=cat(s.parts,keys)
    records=[]
    for i in keys:
        v,f=R.geom(s.parts[i])
        if (v[:,2].max()<52.99 or v[:,2].min()>67.23 or
            v[:,1].max()<HIGH-.01 or s.parts[i].get('id')!='701'):
            continue
        records.append((i,v,f))
    vv=np.concatenate([v for i,v,f in records])
    clo,index,inv=np.unique(vv.round(5),axis=0,return_index=True,return_inverse=True)
    nodes=vv[index]
    n=len(nodes)
    mapping={i:inv[j*8:j*8+8] for j,(i,v,f) in enumerate(records)}
    goal=np.zeros(n)
    y,z=nodes[:,1],nodes[:,2]
    source=BOW_FRAMES
    foot=np.interp(z,[r[0] for r in source],[r[3] for r in source])
    amount=fade((y-HIGH)/.35)*fade((foot-y-.005)/.22)*fade((z-53.)/1.1)*fade((67.22-z)/.9)
    # Fit the solid shoulders outside the recess mouth. The actual depression
    # and both of its native openings are fixed transition boundaries.
    amount*=np.maximum(fade((58.91-z)/1.10),fade((z-62.52)/.95))
    rad=np.linalg.norm(nodes[:,None]-joints[None],axis=2).min(1)
    amount*=fade((rad-.23)/.40)
    passable=(y>HIGH+.00001)&(foot-y>.006)&(z>53.00001)&(z<67.21999)&(abs(nodes[:,0])>.12)&(amount>.0001)
    for i in (fixed_ids&mapping.keys()):
        passable[mapping[i]]=False
    jumps=np.array([[0,.62],[0,-.62],[.21,0],[-.21,0],[.15,.43],[-.15,-.43],[-.15,.43],[.15,-.43]])
    for k in np.flatnonzero(passable):
        x,y,z=nodes[k]
        t=original[(original[:,:,2].min(1)<z+.70)&(original[:,:,2].max(1)>z-.70)]
        pts=np.r_[[[y,z]],np.array([y,z])+jumps]
        row=exterior(pts,t,np.sign(x))
        if (not np.isfinite(row).all() or np.ptp(row)>.65 or
            abs(x)>row[0]+.016 or abs(x)<row[0]-.055):
            continue
        goal[k]=np.clip(row[1:].mean()-row[0],-.056,.056)*amount[k]*np.sign(x)
    active=np.flatnonzero(passable)
    column={k:j for j,k in enumerate(active)}
    rows=[]
    # Build incidences on actual serialized edges, including the diagonal
    # where an adjacent short panel ends on a longer 701 face.
    owners=[set() for k in range(n)]
    edge={}
    for i,_,f in records:
        ids=mapping[i]
        for k in ids:
            owners[k].add(i)
        for tri in ids[f]:
            for a,b in zip(tri,np.roll(tri,1)):
                key=tuple(sorted((a,b)))
                edge.setdefault(key,set()).add(i)
    edges=np.array(list(edge))
    a,b=nodes[edges[:,0]],nodes[edges[:,1]]
    d=b-a
    norm=(d*d).sum(1)
    for k in range(n):
        p=nodes[k]
        ok=(norm>.000025)&np.all(p>=np.minimum(a,b)-.00013,axis=1)&np.all(p<=np.maximum(a,b)+.00013,axis=1)
        ids=np.flatnonzero(ok)
        if not len(ids):
            continue
        f=np.einsum('ij,ij->i',p-a[ids],d[ids])/norm[ids]
        coll=np.linalg.norm(p-a[ids]-f[:,None]*d[ids],axis=1)<.00012
        for ii,t in zip(ids[coll&(f>1.e-5)&(f<1.-1.e-5)],f[coll&(f>1.e-5)&(f<1.-1.e-5)]):
            e=tuple(edges[ii])
            if k in e or not (edge[e]-owners[k]):
                continue
            row=np.zeros(len(active))
            for key,value in ((k,1.),(e[0],t-1.),(e[1],-t)):
                if key in column:
                    row[column[key]]+=value
            if np.linalg.norm(row)>1e-8:
                rows.append(row)
    # Near-identical source corners can fall on either side of a rounding bin.
    # Connect those corner pairs explicitly, even when there is no edge interior.
    for k in range(n):
        close=np.flatnonzero(np.linalg.norm(nodes[k+1:]-nodes[k],axis=1)<.0002)+k+1
        for j in close:
            if (k not in column and j not in column) or owners[k]==owners[j]:
                continue
            row=np.zeros(len(active))
            if k in column:
                row[column[k]]=1.
            if j in column:
                row[column[j]]=-1.
            rows.append(row)
    for i, (x,y,z) in enumerate(nodes):
        if i not in column:
            continue
        mirror=nodes[i]*M
        k=int(np.argmin(np.linalg.norm(nodes-mirror,axis=1)))
        if k>i and k in column and np.linalg.norm(nodes[k]-mirror)<.00014:
            row=np.zeros(len(active));row[column[i]]=row[column[k]]=1.
            rows.append(row)
    keep={i:next(g for g in (GROUP,'Anchor Recesses') if i in s.groups[g]) for i,_,_ in records}
    proposed=goal[active].copy()
    fixed=set()
    def valid(v):
        try:
            p=v
            if N.volume(p,N.F)<0:
                p=p[[1,0,3,2,5,4,7,6]]
            p=B.orient(p)
            p=(p-np.round(p.mean(0)*4.)/4.).astype(np.float32).astype(float)
            return N.volume(p,N.F)>1e-9 and B.jacobian_min(p[:4],p[4:])>=-5e-9
        except ValueError:
            return False
    for _ in range(len(records)):
        constraints=rows.copy()
        for k in sorted(fixed):
            row=np.zeros(len(active));row[column[k]]=1.
            constraints.append(row)
        if constraints:
            _,sigma,vh=np.linalg.svd(np.array(constraints),full_matrices=False)
            basis=vh[sigma>1.e-7]
            goal[active]=proposed-basis.T@(basis@proposed)
        plan=[]
        rejected=set()
        for i,v,f in records:
            ind=mapping[i]
            dx=goal[ind]
            if np.max(abs(dx))<1.e-10:
                continue
            p=v.copy()
            p[:,0]+=dx
            if valid(p):
                plan.append((i,p,float(np.max(abs(dx)))))
            else:
                rejected.update(k for k in ind if k in column)
        if not rejected-fixed:
            break
        fixed.update(rejected)
    for i,v,amount in plan:
        Q.shape(s,v,keep[i],i,'Fair the shoulder using common world-coordinate joins')
    return [(i,amount) for i,v,amount in plan]

