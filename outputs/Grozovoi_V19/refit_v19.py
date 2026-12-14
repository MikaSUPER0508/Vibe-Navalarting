from pathlib import Path
from collections import Counter, defaultdict
import json
import sys

import numpy as np

D=Path(__file__).resolve().parent
ROOT=D.parents[1]
sys.path.insert(0,str(ROOT/'OUTPUT'/'Grozovoi_V18'))
import refit_v18 as A
import verify_v18 as Q

B,N,R,ET=A.B,A.N,A.R,A.ET
BASE=D/'input_marked_V18.na'
PREVIOUS=A.MODEL
MODEL=D/'Grozovoi_V19.na'
MIRROR=np.array([-1.,1.,1.])
TOL=.001
MARK={'0000FF','FF0000','00FF00','FFFF00'}
STERN=-55.5
HULL=R.HULL
DECK=R.DECK

def read(path):
    return A.H.read(path)

def geom(p):
    return A.geom(p)

def xy_samples(t):
    w=np.array([[1.,0,0],[0,1.,0],[0,0,1.],[.50,.50,0],[.50,0,.50],
                [0,.50,.50],[1/3,1/3,1/3],[.22,.32,.46],[.62,.23,.15]])
    return np.einsum('ij,kjm->kim',w,t).reshape(-1,3)

def capture(ship,indices):
    return np.concatenate([v[f] for v,f in (geom(ship.parts[i]) for i in indices)])


def area(poly):
    if len(poly)<3:return 0.
    return abs(float(np.sum(poly[:,0]*np.roll(poly[:,1],-1)-poly[:,1]*np.roll(poly[:,0],-1))*.5))

def intersect(a,b):
    # Convex Sutherland-Hodgman clipping in a planar projection.
    a=np.asarray(a)
    b=np.asarray(b)
    if np.sum(b[:,0]*np.roll(b[:,1],-1)-b[:,1]*np.roll(b[:,0],-1))<0:b=b[::-1]
    for o,e in zip(b,np.roll(b,-1,axis=0)-b):
        if len(a)<3:break
        q=(a[:,1]-o[1])*e[0]-(a[:,0]-o[0])*e[1]
        cut=[]
        for i,j in zip(range(len(a)),np.roll(np.arange(len(a)),-1)):
            if q[i]>=-1e-12:cut.append(a[i])
            if (q[i]>=-1e-12)!=(q[j]>=-1e-12):
                cut.append(a[i]+(a[j]-a[i])*(q[i]/(q[i]-q[j])))
        a=np.array(cut)
    return a

def panel_height(p,xy):
    n=np.cross(p[1]-p[0],p[2]-p[0])
    return p[0,1]-(xy-p[0,[0,2]])@n[[0,2]]/n[1]


def band(v,bit):
    a=np.array([k for k in range(8) if not k&bit])
    return a,a^bit

def thickness_axis(v):
    result=[]
    for bit in (1,2,4):
        a,b=band(v,bit)
        d=v[b]-v[a]
        score=np.linalg.norm(d.mean(0))+np.linalg.norm(d-d.mean(0),axis=1).mean()
        result.append((score,bit,a,b))
    return min(result,key=lambda u:u[0])

def same_style(a,b):
    return (a.get('id')==b.get('id') and
            {k:v for k,v in a.attrib.items() if k!='instanceId'}==
            {k:v for k,v in b.attrib.items() if k!='instanceId'} and
            all(a.find(k).attrib==b.find(k).attrib for k in ('armor','color')))

def read_markings(ship):
    _,prior,_=read(PREVIOUS)
    out=defaultdict(list)
    for i,part in ship.parts.items():
        c=part.find('color')
        if c.get('hex').upper() in MARK:
            out[c.get('hex').upper()].append(i)
            c.set('hex',prior[i].find('color').get('hex'))
            ship.changed[i]='Restore underlying paint after resolving inspection marking'
    return out

def merge_blue(ship,marks):
    group='Hull Midbody'
    keep=[]
    for za,mid,zb in [(43.,45.,47.),(47.,48.75,50.5)]:
        aft=[];fore=[]
        for i in ship.groups[group]:
            v,f=geom(ship.parts[i])
            ends=(v[:,2].min(),v[:,2].max())
            if np.allclose(ends,(za,mid),atol=.000002,rtol=0):aft.append((i,v,f))
            if np.allclose(ends,(mid,zb),atol=.000002,rtol=0):fore.append((i,v,f))
        for i,v,f in aft:
            if i not in marks and not any(j in marks for j,_,_ in fore):continue
            for j,w,g in fore:
                if j not in ship.parts or not same_style(ship.parts[i],ship.parts[j]):continue
                if np.linalg.norm(v[:4]-w[4:],axis=1).max()>TOL:continue
                length=(mid-za)/(zb-za)
                proposed=np.r_[w[:4],v[4:]]
                err=float(np.linalg.norm(v[:4]-(v[4:]*(1-length)+w[:4]*length),axis=1).max())
                if err>.038:continue
                ship.solid(proposed,group,'Merge longitudinal hull bands on shared bulkheads',instance=i)
                ship.remove(j,'Coarsen the blue hull to match the midbody frame pitch')
                keep.append({'id':i,'incorporated':j,'stations':[za,mid,zb],'removed_station_max_m':err})
                break
    if len(keep)<15:raise ValueError(('Blue refit too small',len(keep)))
    return keep

def top_points_at(part,z):
    v,_=geom(part)
    p=v[np.abs(v[:,2]-z)<.0001]
    top={}
    for x,y,z in p:
        key=round(float(x),5)
        if key not in top or top[key][1]<y:
            top[key]=np.array([x,y,z])
    return sorted(top.values(),key=lambda q:q[0])

def fix_yellow(ship,marks):
    if set(marks)!={315,316,317,318,319,320,8705,8707}:
        raise ValueError(('Unexpected yellow markings',marks))
    center,outer=top_points_at(ship.parts[8707],55.47)
    c0,edge0=top_points_at(ship.parts[320],53.)
    center0=np.array([0.,c0[1],c0[2]])
    lam=float(c0[0]/edge0[0])
    inner=center+lam*(outer-center)
    boxes=[]
    for sign in (-1,1):
        mask=np.array([sign,1.,1.])
        center_side='Deck'
        for a,b,c,d in ((center0,c0,center,inner),(c0,edge0,inner,outer)):
            front=np.array([c,d,c-[0,.235101,0],d-[0,.108,0]])*mask
            back=np.array([a,b,a-[0,a[1]-4.898563,0],b-[0,b[1]-4.898563,0]])*mask
            # Keep the former flat plate bottom at either end.
            front[2:,1]=4.981899
            new=ship.solid(np.r_[front,back],center_side,'Give the yellow deck one continuous camber through Z=53',DECK)
            boxes.append(new)
    for i in (8705,8707):ship.remove(i,'Replace the two deck plates with the Z=53 crown mismatch')
    return {'replacements':boxes,'replaced':[8705,8707],'shared_station_z':53.,
            'aligned_cross_section':np.array([center0,c0,edge0]).tolist()}

def altered_rim_backing(ship,i,depth):
    v,_=geom(ship.parts[i])
    _,_,qa,qb=thickness_axis(v)
    # Identify the original source-side face before adjusting the exposed end of its backing.
    tri=A.T
    subset=tri[np.all((tri.min(1)<=v.max(0)+.15)&(tri.max(1)>=v.min(0)-.15),axis=1)]
    if not len(subset):raise ValueError(('No source reference',i))
    err=[A.H.distance(v[k],subset).mean() for k in (qa,qb)]
    inward=(qa,qb)[int(err[1]>err[0])]
    for shift in (depth,.85*depth,.65*depth,.52*depth):
        p=v.copy()
        p[inward,1]-=shift
        try:
            ship.solid(p,member(ship,i),'Lower the hidden backing under the adjoining deck surface',instance=i)
            return {'id':i,'move_m':shift,'backing_vertices':inward.tolist()}
        except ValueError:
            continue
    return {'id':i,'move_m':0.,'backing_vertices':inward.tolist()}

def member(ship,i):
    return next(g for g,ids in ship.groups.items() if i in ids)

def pad_green(ship,marks):
    if set(marks)!={11819,11823,11893,11895}:
        raise ValueError(('Unexpected green markings',marks))
    forward=geom(ship.parts[7858])[0]
    end=forward[np.abs(forward[:,2]-STERN)<.00003]
    end_top=end[np.argsort(end[:,1])[-2:]]
    e0=end_top[np.argmax(end_top[:,0])]
    d0=end_top[np.argmin(end_top[:,0])]
    e1=np.array([5.8155,3.5385,-58.4985])
    d1=np.array([5.7675,3.4485,-58.4985])
    # Carry the cross-section of the connected existing outer rim into the green zone.
    a0=np.array([5.556891,2.315773,STERN])
    a1=np.array([5.121,1.311,-58.4985])
    b0=np.array([5.665987,2.702883,STERN])
    p0=np.array([5.904816,3.468888,STERN])
    p1=e1-(e1-a1)*(.119/(e1[1]-a1[1]))
    b1=a1+(p1-a1)*((b0[1]-a0[1])/(p0[1]-a0[1]))
    back=np.array([d1,e1,d1-[0.,.025,0.],p1])
    front=np.array([d0,e0,[5.794816,3.468888,STERN],p0])
    new=[]
    for sign in (-1,1):
        mask=np.array([sign,1.,1.])
        i=ship.solid(np.r_[front,back]*mask,'Deck Edges',
                     'One co-edged closed fascia replaces the overlapping aft deck strips',HULL)
        new.append(i)
    remove=[11885,11886,11893,11894,11895,11896]
    for i in remove:ship.remove(i,'Remove overlapping green deck, lip or hidden liner')
    shell=[]
    for i in (11819,11823,11631,11632):
        ship.remove(i,'Replace the adjacent thin shell wedges with shared transverse solids')
    for lo0,hi0,lo1,hi1 in ((a0,b0,a1,b1),(b0,p0,b1,p1)):
        vf=np.array([hi0,hi0*MIRROR,lo0,lo0*MIRROR])
        va=np.array([hi1,hi1*MIRROR,lo1,lo1*MIRROR])
        shell.append(ship.solid(np.r_[vf,va],'Stern Hull','Two shared full-width bands meeting the aft fascia',HULL))
    return {'new_fascias':new,'removed_plates':remove,'new_side_bands':shell,
            'deck_seam_world_m':[d0.tolist(),d1.tolist()],
            'side_seam_world_m':[p0.tolist(),p1.tolist()]}

def top_at_station(ship,group,sign,z):
    res=[]
    for i in ship.groups[group]:
        v,f=geom(ship.parts[i])
        if not (v[:,2].min()-1e-5<=z<=v[:,2].max()+1e-5 and max(v[:,0]*sign)>6.56):
            continue
        s=z
        if abs(s-v[:,2].max())<.000025:s-=.000025
        if abs(s-v[:,2].min())<.000025:s+=.000025
        tr=v[f]
        lines=A.section_lines(tr,2,s)
        if len(lines):
            p=lines.reshape(-1,3)
            p=p[p[:,0]*sign>6.53]
            if len(p):res.extend(p)
    if not res:raise ValueError(('Could not locate stern fascia',z))
    return max(res,key=lambda q:(q[1],q[0]*sign)).copy()

def fit_red(ship,ids):
    # Use the outside upper hull, the fascia and both faces of the existing screen.
    # The fascia may be shallower than the shell. Moving its bottom rim onto the hull
    # and its crest below the screen plane joins the entire wall across both surfaces.
    variants=[]
    for sign in (-1,1):
        rails={}
        zs=[14.8665,18.,19.5015,22.2328,23.,24.528,24.957]
        zn=np.array(zs)
        route={}
        wall={}
        old_crest=[]
        for i in ids:
            v,_=geom(ship.parts[i])
            if v[:,0].mean()*sign>0:wall[i]=v
        take=[]
        for i in ship.groups['Deck Edges']:
            v,_=geom(ship.parts[i])
            if min(v[:,0]*sign)<6.48 or v[:,2].max()<14.86649 or v[:,2].min()>24.95701 or v[:,1].max()>3.68:continue
            lo,hi=v[:,2].min(),v[:,2].max()
            if lo<12.99 or hi>27.00001:continue
            endpts=[]
            for z in (lo,hi):
                k=np.flatnonzero(np.abs(v[:,2]-z)<.00003)
                if len(k)!=4:continue
                out=k[np.argsort(v[k,0]*sign)[-2:]]
                a,b=sorted(out,key=lambda k:v[k,1])
                endpts.append((a,b))
                if 14.86649<=z<=24.95701:old_crest.append(v[b])
            if len(endpts)==2:rails[i]=(v,endpts)
        c=defaultdict(list)
        for q in old_crest:c[round(float(q[2]),4)].append(q)
        curve=np.array([max(v,key=lambda q:q[0]*sign) for _,v in sorted(c.items())])
        peak_points=curve[:,[0,1]]
        # Interpolate only between the established changes of wall slope.
        wall_knots=np.array([14.8665,19.5015,22.2328,24.528,24.957])
        hull_line=[]
        for z in wall_knots:
            p=top_at_station(ship,'Hull Midbody',sign,z)
            old=np.array([np.interp(z,curve[:,2],curve[:,j]) for j in (0,1)])
            # The fascia tapers into the wall rather than projecting outwards as a stepped sill.
            x=np.clip(p[0]*sign-.010,old[0]*sign-.020,old[0]*sign+.027)*sign
            hull_line.append([x,old[1],z])
        pe=np.array(hull_line)
        def line(z):
            return np.array([np.interp(z,pe[:,2],pe[:,j]) for j in range(2)])
        for i,(v,ends) in rails.items():
            p=v.copy()
            for a,b in ends:
                z=v[b,2]
                if not 14.86649<=z<=24.95701:continue
                hc=top_at_station(ship,'Hull Midbody',sign,z)
                p[a,:2]=hc[:2]
                p[b,:2]=line(z)
                # Trim possible inverted root corners after bringing the seat to the side hull.
                if p[a,1]>p[b,1]-.008:p[a,1]=p[b,1]-.008
            if np.linalg.norm(p-v,axis=1).max()>.000001:
                ship.solid(p,'Deck Edges','Bring the fascia from the side hull to the common screen crest',instance=i)
                take.append(i)
        for i,v in wall.items():
            p=v.copy()
            feet=np.flatnonzero((v[:,1]<3.675)&(v[:,0]*sign>6.48))
            for k in feet:
                near=feet[np.abs(v[feet,2]-v[k,2])<.025]
                if len(near)!=2:continue
                outer=near[np.argmax(v[near,0]*sign)]
                z=v[outer,2]
                x,y=line(z)
                p[k]=[x if k==outer else x-sign*.022,y,z]
            ship.solid(p,'Upper Screens','Seat the screened wall on the same crest as the side fascia',instance=i)
        variants.append({'side':sign,'screens':list(wall),'fascia':list(rails),
                         'changed_fascia':take,'crest':pe.tolist()})
    return variants

def outer_pair(v,f,bit,sign):
    a,b=band(v,bit)
    edge=a if v[a,0].mean()*sign>v[b,0].mean()*sign else b
    e=set(edge.tolist())
    ff=np.array([i for i in f if set(i.tolist())<=e])
    if ff.shape!=(2,3):raise ValueError(('Non-701 face pair',ff))
    tr=v[ff]
    normal=B.unit(B.normal(tr).sum(0))
    if normal[0]*sign<.11:return None
    return v[edge],tr

def fit_solid_stern(ship):
    g='Stern Hull'
    records={1:[],-1:[]}
    hull=np.concatenate([v[f] for i in ship.groups[g] if ship.parts[i].get('id')=='701'
                         for v,f in [geom(ship.parts[i])] if v[:,2].max()>=-65.11 and v[:,2].min()<=STERN+.0001])
    for i in ship.groups[g]:
        p=ship.parts[i]
        if p.get('id')!='701':continue
        v,f=geom(p)
        side=int(np.sign(v[:,0].mean()))
        if not side or v[:,2].min()<-65.0001 or v[:,2].max()>STERN+.00005 or (v[:,0]*side).min()<.12:
            continue
        # Keep the shaft brackets and the recessed/rising stern face in their own parts.
        if v[:,1].max()>3.38:
            continue
        thick,bit,_,_=thickness_axis(v)
        if thick>.075:continue
        q=outer_pair(v,f,bit,side)
        if q is None:continue
        qpts,tri=q
        area_yz=sum(area(j[:,1:]) for j in tri)
        if area_yz<.070:continue
        records[side].append((i,qpts,tri,area_yz))

    chosen=[]
    used=set()
    projected=[]
    keel=hull[:,:,[1,0,2]]
    for i,q,tri,area_yz in sorted(records[1],key=lambda j:-j[3]):
        if i not in ship.parts:continue
        for j,p,back,area2 in records[-1]:
            if j in used or not same_style(ship.parts[i],ship.parts[j]):continue
            d=np.linalg.norm(q[:,None]-p[None]*MIRROR,axis=2)
            if max(d.min(0).max(),d.min(1).max())>TOL*.92:continue
            if len(set(d.argmin(1)))!=4:continue
            patch=tri[:,:,1:]
            if any(area(intersect(a,b))>5e-6 for a in patch for prev in projected for b in prev):
                continue
            # Only fill transverse sections starting at the visible hull, with both
            # port and starboard sides matching the real exterior on that projection.
            xyz=np.array([[.22,.32,.46],[.62,.23,.15],[.15,.62,.23],[.23,.15,.62],[1/3,1/3,1/3]])
            xp=np.einsum('ij,kjm->kim',xyz,tri).reshape(-1,3)
            bottom=-Q.exterior(np.c_[np.zeros(len(xp)),xp[:,2]],keel,-1.)
            if not np.isfinite(bottom).all() or np.any(xp[:,1]<bottom-.001):continue
            local=hull[(hull[:,:,2].max(1)>=q[:,2].min()-.001)&(hull[:,:,2].min(1)<=q[:,2].max()+.001)]
            side_max=Q.exterior(xp[:,1:],local,1.)
            side_min=Q.exterior(xp[:,1:],local,-1.)
            if (not np.isfinite(side_max).all() or not np.isfinite(side_min).all()
                    or max(np.max(abs(side_max-xp[:,0])),np.max(abs(side_min-xp[:,0])))>.004):
                continue
            side_q=(q+p[d.argmin(1)]*MIRROR)*.5
            # Keeping the original side face order retains its triangulated diagonal.
            # R.solid reorients the completed 701 by its actual forward cross-section.
            cells=np.r_[side_q,side_q*MIRROR]
            before=ship.parts[i]
            try:
                ship.solid(cells,g,'Replace paired thin outer hull panels with one full-width 701',instance=i)
            except ValueError:
                continue
            nv,nf=geom(ship.parts[i]);tr_new=nv[nf]
            depth=max(A.H.distance(xy_samples(tri),tr_new).max(),
                      A.H.distance(xy_samples(back),tr_new).max())
            if depth>TOL:
                # Do not introduce a new diagonal or a seam along the kept outer surface.
                ship.place(before,g,'Restore the compatible original hull face order',instance=i)
                continue
            ship.remove(j,'Mirrored outer plating is part of a full-width hex now')
            used.add(j);projected.append(patch)
            chosen.append({'id':i,'replaces':[i,j],'observed_surface_deviation_m':float(depth),
                           'area_yz_m2':area_yz,'bounds':[nv.min(0).tolist(),nv.max(0).tolist()]})
            break
    return chosen


def clip_stern_shoulder(ship):
    # The long quarter plating reaches aft of the chain-pipe keepout.
    # Cut it on shared planes and fill only the part ahead of the keepout
    # and below the weather deck.
    g='Stern Hull'
    old=(11713,11714)
    zcut,ycut=-64.70,3.38
    parts=[ship.parts[i] for i in old]
    skins=[]
    for part in parts:
        v,f=geom(part)
        sign=float(np.sign(v[:,0].mean()))
        _,bit,_,_=thickness_axis(v)
        a,b=band(v,bit)
        ext=a if np.mean(v[a,0])*sign>np.mean(v[b,0])*sign else b
        inside=ext^bit
        _,hull=outer_pair(v,f,bit,sign)
        skins.append((sign,hull,(v[inside]-v[ext]).mean(0)))
    sign,first,back=skins[0]
    distance=A.H.distance(xy_samples(first*MIRROR),skins[1][1])
    if distance.max()>TOL:raise ValueError(('Incompatible aft shoulder mirror',distance.max()))

    def sectors(tri,planes):
        for ax,value,sg in planes:
            tri=B.clip(tri,ax,value,sg)
            if len(tri)<3:return []
        # Clipping a convex triangle preserves convexity and the original plane.
        if len(tri)>4:return [t for t in A.triangulate(tri) if area(t[:,1:])>1.e-7]
        return [tri]

    core=[];skin=[]
    for tri in first:
        for q in sectors(tri,[(2,zcut,1),(1,ycut,-1)]):
            paired=q*MIRROR
            core.append(A.plate(ship,q,paired,g,'Full-width shoulder band below the deck and ahead of the anchor bore'))
        for planes in ([(2,zcut,-1)],[(2,zcut,1),(1,ycut,1)]):
            for q in sectors(tri,planes):
                for sign,source,direction in skins:
                    a=q if sign>0 else q[::-1]*MIRROR
                    if len(a)==3 and np.linalg.norm(B.normal(a))<1e-8:continue
                    a=a.copy()
                    under_rim=(a[:,1]>3.50)&(a[:,2]>=-65.002)&(a[:,2]<=zcut+.000005)
                    a[under_rim,1]-=.00245
                    inner=a+direction
                    # Keep the roof-facing edge of the backing beneath the deck rim.
                    inner[a[:,1]>3.385,1]-=.012
                    for axis,value,_ in planes:
                        fixed=abs(a[:,axis]-value)<.000001
                        inner[fixed,axis]=value
                    skin.append(A.plate(ship,a,inner,g,'Continue the aft shoulder locally around the protected deck and chain pipe'))

    union=capture(ship,core+skin+[11542,11543])
    maximum=max(float(A.H.distance(xy_samples(t),union).max()) for _,t,_ in skins)
    if maximum>TOL:raise ValueError(('Aft shoulder refit deviates at its outer face',maximum))
    for i in old:ship.remove(i,'Replace the long paired shoulder plates outside the hawse keepout')
    return {'full_width_ids':core,'skin_ids':skin,'old_ids':list(old),
            'cut_z_m':zcut,'cut_y_m':ycut,'maximum_sampled_outer_displacement_m':maximum}

def main():
    assert A.digest(BASE)=='fabc856ecc7fc077ed73a8ec24e46b04ab489aa768baea29bcdd7219fc06094f'
    assert A.digest(A.OBJ)==A.SOURCE_HASH
    R.INPUT=BASE
    R.OUT=D
    R.MODEL=MODEL
    ship=R.Ship()
    marks=read_markings(ship)
    result={}
    result['yellow']=fix_yellow(ship,marks['FFFF00'])
    result['blue']=merge_blue(ship,marks['0000FF'])
    result['green']=pad_green(ship,marks['00FF00'])
    result['red']=fit_red(ship,marks['FF0000'])
    result['full_width_stern']=fit_solid_stern(ship)
    result['stern_shoulder']=clip_stern_shoulder(ship)
    result['deck_backings']=[]
    for i,depth in [(11549,.010),(11550,.010),(11656,.014),(11657,.014),
                    (11757,.006),(11758,.006),(11873,.006),(11874,.006),
                    (11153,.004),(11154,.004),(11296,.004),(11297,.004),
                    ]:
        if i in ship.parts:
            result['deck_backings'].append(altered_rim_backing(ship,i,depth))

    for i in (11475,11479):
        v,f=geom(ship.parts[i])
        near=capture(ship,[k for name in ('Deck','Bow Hull') for k in ship.groups[name]
                           if k not in (11475,11479) and
                           np.all(geom(ship.parts[k])[0].min(0)<v.max(0)+.08) and
                           np.all(geom(ship.parts[k])[0].max(0)>v.min(0)-.08)])
        side=v[f[2:4]]
        if A.H.distance(xy_samples(side),near).max()>TOL:raise ValueError(('Visible lip would be lost',i))
        ship.remove(i,'Remove a redundant bow lip plate with a duplicate visible face')

    ship.finish()
    root=ET.parse(MODEL)
    root.find('ship').set('description','Grozovoi V19 | deck, bulwark joins and full-width stern sections')
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    A.MODEL=MODEL
    A.BASE=BASE
    A.verify(ship,result)
    result['marked_input_sha256']=A.digest(BASE)
    result['obj_sha256']=A.digest(A.OBJ)
    result['original_markers']=marks
    (D/'Build.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print({k:len(result[k]) for k in ('blue','full_width_stern','deck_backings')},result['parts_after'],flush=True)

if __name__=='__main__':
    main()

