from pathlib import Path
import sys
import json
from collections import Counter

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'gw96_v5'))
from rework import load, F, JAC, JAC_SIGN, native, normals, np, sha, f32_world, ET, v4, cKDTree
from scipy.optimize import least_squares

INPUT=D/'input.na'
OUT=D/'candidate.na'
REAR=list(range(2446,2461))+list(range(2741,2745))+[2749]
NOSE=list(range(2466,2481))+list(range(2745,2749))+[2751]
PREVIOUS=list(range(2426,2446))+list(range(2584,2598))
ANCHOR=list(range(2406,2426))+list(range(2577,2584))
ANCHOR_TOUCH=list(range(2426,2442))+[2444]+list(range(2584,2591))
PAIRED_CROWN=[2750,2752]


def side_normals(p,where):
    # These are the actual 701s' outward triangles meeting each former.
    t=p[:,[6,0,2] if where=='front' else [4,0,6]]
    n=normals(t)
    return n/np.linalg.norm(n,axis=1)[:,None]


def angle(a,b):
    return np.rad2deg(np.arccos(np.clip(np.einsum('ij,ij->i',a,b),-1.,1.)))


def frame(parts,front=True):
    lo,hi=[2,0] if front else [6,4]
    return np.r_[parts[0,lo:lo+1],parts[:,hi]]


def references(edges,parts):
    result=[]
    for a,b in edges:
        midpoint=(a+b)/2
        seg=parts[:,[2,0]]
        dv=seg[:,1]-seg[:,0]
        t=np.clip(((midpoint-seg[:,0])*dv).sum(1)/(dv*dv).sum(1),0.,1.)
        distance=np.linalg.norm(midpoint-(seg[:,0]+t[:,None]*dv),axis=1)
        i=distance.argmin()
        assert distance[i]<.0008, (distance[i],midpoint.tolist())
        result.append(i)
    return result


def normalize_station(q,old,desired):
    result=q.copy()
    distance=np.linalg.norm(result[:,:,None,:]-old,axis=3)
    ix=distance.argmin(2)
    use=distance.min(2)<.0001
    result[:,:,0][use]=desired[ix[use],0]
    return result


def report(a,b):
    return dict(median_deg=float(np.median(a)),max_deg=float(max(a)),aft_max_deg=float(max(b)),
                aft_median_deg=float(np.median(b)),angles_deg=a.round(3).tolist(),
                aft_angles_deg=b.round(3).tolist())


def fit(g):
    back=np.array([g[i] for i in REAR])
    front=np.array([g[i] for i in NOSE])
    backward=frame(back,False)
    current=frame(back,True)
    limit=frame(front,True)
    assert np.linalg.norm(current-frame(front,False),axis=1).max()<.0001
    preceding=np.array([g[i] for i in PREVIOUS])
    aref=references(back[:,[4,6]],preceding)
    old_refs=side_normals(preceding[aref],'front')
    anchor_parts=np.array([g[i] for i in ANCHOR_TOUCH])
    anchor_refs=np.array([g[i] for i in ANCHOR])
    anchor_index=references(anchor_parts[:,[4,6]],anchor_refs)
    anchor_normals=side_normals(anchor_refs[anchor_index],'front')
    anchor_previous_indices=[PREVIOUS.index(i) for i in ANCHOR_TOUCH]
    old_anchor=angle(anchor_normals,side_normals(anchor_parts,'back'))
    old_d,old_a=joint_normals(back,front,old_refs)

    def candidate(x):
        bend=backward.copy()
        bend[1:,0]=x[:len(current)-1]
        shared=current.copy()
        shared[1:,0]=x[len(current)-1:]
        old=np.r_[backward,current]
        new=np.r_[bend,shared]
        all_current=np.r_[old,old*[-1,1,1]]
        all_solved=np.r_[new,new*[-1,1,1]]
        a=normalize_station(back,all_current,all_solved)
        b=normalize_station(front,all_current,all_solved)
        p=shift_previous(preceding,backward,bend)
        return bend,shared,a,b,p

    def residual(x):
        bend,new,a,b,p=candidate(x)
        aa=side_normals(a,'front')
        bb=side_normals(b,'back')
        ca=side_normals(a,'back')
        aft=side_normals(p[aref],'front')
        anchor=side_normals(p[anchor_previous_indices],'back')
        mid1=side_normals(p[-14:-7],'front')
        mid2=side_normals(p[-7:],'back')
        error=np.r_[(aa-bb).ravel(), 1.10*(ca-aft).ravel(),
                    1.45*(anchor-anchor_normals).ravel(),.55*(mid1-mid2).ravel()]
        xz=new[:,0]-current[:,0]
        qa=bend[:,0]-backward[:,0]
        return np.r_[error,.25*np.diff(xz,2),.25*np.diff(qa,2),.16*qa,.13*xz]
    original=np.r_[backward[1:,0],current[1:,0]]
    x0=np.maximum(original,.0015)
    lo=np.maximum(.0005,original-.44)
    hi=original+.19
    sol=least_squares(residual,x0,bounds=(lo,hi),xtol=1e-9,ftol=1e-9)
    assert sol.success
    adj_a,adj_b,a,b,p=candidate(sol.x)
    new_d,new_a=joint_normals(a,b,side_normals(p[aref],'front'))
    anchor=angle(anchor_normals,side_normals(p[anchor_previous_indices],'back'))
    before=report(old_d,old_a)|{'back_fade_max_deg':float(max(old_anchor))}
    after=report(new_d,new_a)|{'back_fade_max_deg':float(max(anchor))}
    return (backward,current),(adj_a,adj_b),before,after


def shift_previous(parts,old,new):
    result=parts.copy()
    d=new[:,0]-old[:,0]
    for no,p in enumerate(result):
        ident=PREVIOUS[no]
        for j,q in enumerate(p):
            if abs(q[0])<1e-6:
                continue
            pos=q*np.array([np.sign(q[0]),1,1])
            seg=old[1:]-old[:-1]
            h=pos-old[:-1]
            t=np.clip((h*seg).sum(1)/(seg*seg).sum(1),0.,1.)
            dist=np.linalg.norm(h-t[:,None]*seg,axis=1)
            index=dist.argmin()
            if dist[index]<.00075:
                delta=(1-t[index])*d[index]+t[index]*d[index+1]
                p[j,0]+=np.sign(q[0])*delta
            elif ((2584<=ident<=2590 and j<4) or (2591<=ident<=2597 and j>=4)):
                p[j,0]+=np.sign(q[0])*.5*np.interp(q[1],old[:,1],d)
    return result


def joint_normals(a,b,prev):
    return angle(side_normals(a,'front'),side_normals(b,'back')),angle(prev,side_normals(a,'back'))


def deck_triangles(v):
    t=v[:,F].reshape(-1,3,3)
    n=normals(t)
    return t[n[:,1]>.94*np.linalg.norm(n,axis=1)]


def trimmed_deck(g,updated):
    from orthogonal import cut
    stations=(float(g[2825][4,2]),float(g[2825][0,2]),float(g[2826][0,2]))
    roof=deck_triangles(np.array([updated.get(i,g[i]) for i in range(2442,2446)]+
                                 [updated[i] for i in [2749,2750,2751,2752]]))
    extents=[]
    for k,z in enumerate(stations):
        crossing=cut(roof,z+1e-6).reshape(-1,2)
        rim=np.max(abs(crossing[:,0]))
        inset=min(.24,.2*rim)
        extents.append(rim-inset)
    new={}
    for i in [2821,2824,2825,2826]:
        q=g[i].copy()
        for z,w in zip(stations,extents):
            at=abs(q[:,2]-z)<1e-5
            if not at.any():
                continue
            outside=at if i>=2825 else at & (abs(q[:,0])>1.6)
            q[outside,0]=np.sign(q[outside,0])*w
        new[i]=q
    return new


def write_x(part,q,old):
    # All affected live pieces have identity rotation/scale. Keep their pivot,
    # material and XML fields, and only write moved local X coordinates.
    pivot=np.float32(part.find('position').get('x'))
    fields=part.find('vertexData')
    for vertices, before, label in zip(q,old,native.PRE):
        if abs(vertices[0]-before[0])<1e-8:
            continue
        world=np.float32(vertices[0])
        local=np.float32(world-pivot)
        nearby=np.array([local,np.nextafter(local,np.float32(np.inf)),np.nextafter(local,np.float32(-np.inf))])
        value=nearby[np.argmin(abs(pivot+nearby-world))]
        fields.set(label+'x',format(float(value),'.9g') if value else '0')


def build():
    p,v,c=load(INPUT)
    g={int(q.get('instanceId')):w for q,w in zip(p,v)}
    original,adjusted,before,trial=fit(g)
    old=np.r_[original[0],original[1]]
    new=np.r_[adjusted[0],adjusted[1]]
    ids=REAR+NOSE+PAIRED_CROWN
    refit=normalize_station(np.array([g[i] for i in ids]),np.r_[old,old*[-1,1,1]],np.r_[new,new*[-1,1,1]])
    preceding=shift_previous(np.array([g[i] for i in PREVIOUS]),original[0],adjusted[0])
    updated=dict(zip(ids,refit))|dict(zip(PREVIOUS,preceding))
    updated.update(trimmed_deck(g,updated))
    assert len(g)==1184
    marked={int(part.get('instanceId')) for part,col in zip(p,c) if col=='FF0000'}
    assert marked==set(NOSE[:-1])|{2752},marked
    reference=ET.parse(D.parent/'gw96_v5'/'candidate.na')
    paint={int(part.get('instanceId')):part.find('color').get('hex')
           for part in reference.findall('./ship/part') if int(part.get('instanceId')) in marked}
    doc=ET.parse(INPUT)
    ship=doc.find('ship')
    changed=set()
    for q in ship.findall('part'):
        i=int(q.get('instanceId'))
        if i in updated and np.max(abs(updated[i]-g[i]))>1e-8:
            write_x(q,updated[i],g[i])
            changed.add(i)
        if i in marked:
            q.find('color').set('hex',paint[i])
            changed.add(i)
    ship.set('description','GW96 | Faired bow transition and thin trapezoid deck')
    ET.indent(doc)
    doc.write(OUT,encoding='utf-8',xml_declaration=True)
    return g,updated,changed,marked,before,trial


if __name__=='__main__':
    _,_,changed,marked,before,trial=build()
    print('parts changed',len(changed),'marked restored',len(marked))
    print('marked seam',before['max_deg'],trial['max_deg'],'aft join',trial['aft_max_deg'])
