
from survey_v21 import *
from pair_v21 import pair_candidates, shell_faces
from copy import deepcopy
from verify_v19 import mesh as triangles_for, local_distance
from verify_v18 import duct_checks, shell_meshes
from deck_overlap import scan
from validate_v8 import exterior
import json

B,N,S=Q.B,Q.N,Q.S
M=Q.MIRROR
OUT=D/'Grozovoi_V21.na'
WATER=Q.DARK_TOP
HULL=S.HULL
DECK=S.DECK
ARMOR_DOC=json.loads((A.D/'Verification.json').read_text('utf8'))
PAST=json.loads((Q.D/'Build.json').read_text('utf8'))
THRESH=.001

def section_part(s,a,b,g,col,reason,source=None):
    a,b=np.asarray(a),np.asarray(b)
    arr=[]
    for lo,hi in (a,b):
        arr.extend((hi,hi*M,lo,lo*M))
    ident=s.solid(np.array(arr),g,reason,col)
    if source is not None:
        Q.style(s.parts[ident],source,col)
    return ident

def straightened_width(xy, tile, z, reference):
    hit=exterior(np.c_[xy,np.full(len(xy),z)],tile,1.)
    return np.where(np.isfinite(hit),hit,reference)

def yellow_layers(s):
    out=[]
    for i in yellow:
        v,f=mesh[i]
        original=s.parts[i]
        parent=group[i]
        rows=[v[:4],v[4:]]
        if abs(v[:4,2].mean()-v[4:,2].mean())<.1:
            raise ValueError(('Yellow strake is not longitudinal',i))
        halves=[]
        for row in rows:
            right=sorted(row[row[:,0]>0],key=lambda q:q[1])
            low,high=right
            z=round(float(row[:,2].mean()),4)
            mid=(low+high)*.5
            # Source curvature at the midpoint, calibrated to the original
            # two shared corners. Taper back to the fixed end frames.
            x=straightened_width(np.array([low[1],mid[1],high[1]]),A.T,z-.000002,
                                    np.array([low[0],mid[0],high[0]]))
            delta=x[1]-.5*(x[0]+x[2])
            gain=np.interp(z,[27.,31.,41.,43.,47.,50.5,53.,55.47],[0.,1.,1.,0.,1.,1.,0.,0.])
            mid[0]+=np.clip(delta,-.14,.14)*gain
            halves.append([low,mid,high])
        news=[]
        for n in (0,1):
            news.append(section_part(s,halves[0][n:n+2],halves[1][n:n+2],parent,HULL,
                                     'Bisect the marked strake on shared source-curvature frames',original))
        out.append({'old':i,'new':news,'half_profiles':np.asarray(halves).tolist()})
        s.remove(i,'Replace the coarse forward strake with two four-sided transverse bands')
    return out

OLD_STERN={4520,4521,4522,4531,4532,4533,11817,11818,11822,12114,12115,12116,12121,12122,12123}
REMOVE_FINS={11521,11522,11523,11524,11546,11547,11552,11553,11555,11556,
             11587,11588,11627,11628,11637,11638,11671,11672,11684,11685,
             11686,11687,11689,11690,11739,11740,11741,11742,11775,11776,
             11777,11778,11861,11862,11891,11892}
OUTBOARD_END={11656,11657,11680,11681,11769,11770,12117,12118,12124,12125,12325,12326}
# Installed end frames and selected source stations between them.
# Z, lower (X,Y), intermediate levels, upper hull (X,Y).
STERN_FRAMES=[
  (-52.0,(5.235590,.437560),1.590510,2.661754,(6.034579,3.46)),
  (-53.75,(5.151877,.513043),1.608,2.680,(5.969697,3.464444)),
  (-55.5,(5.052303,.594227),1.67769,2.702883,(5.904816,3.468888)),
  (-58.4985,(5.121,1.311),1.788,2.72,(5.806576,3.5145)),
  (-61.6,None,2.165,2.748,None),
  (-64.7,(5.16935236,2.3908693),2.58406474,2.7772603,(5.55364617,3.5571)),
]
STERN_ROOF=[
  (-55.5,5.814146,3.5346217,5.924146,3.53088784,5.904816,3.468888),
  (-58.4985,5.7675,3.5385,5.8155,3.5385,5.806576,3.5145),
  (-64.7,5.4998,3.5571,5.55364617,3.5571,5.55364617,3.5571),
]
def aft_sections(s):
    tri=triangles_for(ps,gs['Stern Hull'])
    def sample(z,y):
        ref=exterior(np.array([[y,z]]),A.T,1.)[0]
        saved=exterior(np.array([[y,z+1e-6]]),tri,1.)[0]
        if z<=-55.499 and z>=-64.70001 and np.isfinite(ref):
            return ref
        return saved
    frames=[]
    for z,low,y1,y2,high in STERN_FRAMES:
        if low is None:
            f=(z+58.4985)/(-64.7+58.4985)
            low=np.array(STERN_FRAMES[3][1])*(1-f)+np.array(STERN_FRAMES[-1][1])*f
            r1,r2=STERN_ROOF[1],STERN_ROOF[2]
            high=(np.array(r1[-2:])*(1-f)+np.array(r2[-2:])*f)
        width1,width2=sample(z,y1),sample(z,y2)
        if z==-52:
            v=mesh[4520][0]
            width1,y1=v[0,:2]
            v=mesh[4521][0]
            width2,y2=v[0,:2]
            low=mesh[4520][0][2,:2]
            high=mesh[4522][0][0,:2]
        if z==-53.75:
            low=mesh[4520][0][6,:2]
            high=mesh[4522][0][4,:2]
        if z==-55.5:
            low=mesh[4531][0][6,:2]
            width1,y1=mesh[4531][0][4,:2]
            width2,y2=mesh[4532][0][4,:2]
            high=mesh[4533][0][4,:2]
        if z==-64.7:
            width1=5.22958797
            width2=5.28982310
        frames.append(np.array([[*low,z],[width1,y1,z],[width2,y2,z],[*high,z]]))
    out=[]
    for a,b in zip(frames,frames[1:]):
        for j in range(len(a)-1):
            out.append(section_part(s,a[j:j+2],b[j:j+2],'Stern Hull',HULL,
                                     'Refit the marked stern into continuous near-horizontal closed strakes'))
    for i in OLD_STERN:
        s.remove(i,'Replace the irregular upper stern subdivisions with common transverse sections')
    return dict(ids=out,frames=np.asarray(frames).tolist())

def aft_roof(s):
    # Raise the outermost corner of the existing weather deck to the original
    # upper shell ordinate. The rest of the deck retains its camber.
    for i in (11654,11655,11695,11696,11761,11762):
        v,_=R.geom(s.parts[i])
        p=v.copy()
        for k,(x,y,z) in enumerate(v):
            if abs(abs(x)-5.7675)<.00008 and abs(z+58.4985)<.00008:
                p[k,1]+= .090
            if abs(abs(x)-5.487)<.00008 and abs(z+64.9965)<.00008:
                p[k,1]+= .087
            if abs(abs(x)-5.448)<.00008 and abs(z+66.306)<.00008:
                p[k,1]+= .082
            if abs(abs(x)-4.098)<.00008 and abs(z+66.75)<.00008:
                p[k,1]+= .084
        Q.shape(s,p,'Deck',i,'Set the outboard weather deck corner on the common sheer')
    for i in (7857,7858):
        p=s.parts[i]
        p.find('color').set('hex',DECK)
        s.changed[i]='Give the flush weather deck rim and main deck a single finish'
    # One closed rim band per actual deck edge, joined to the inboard roof
    # and the external 701 band along their shared straight edges.
    rows=[
      ([-55.5,5.814146,3.5346217,5.924146,3.53088784,5.904816,3.468888],
       [-58.4985,5.7675,3.5385,5.8155,3.5385,5.806576,3.5145]),
      ([-58.4985,5.7675,3.5385,5.8155,3.5385,5.806576,3.5145],
       [-64.9995,5.487,3.558,5.541,3.558,5.532,3.532]),
      ([-64.9995,5.487,3.558,5.541,3.558,5.532,3.532],
       [-66.3525,5.448,3.562,5.4885,3.5625,5.451,3.537]),
      ([-66.3525,5.448,3.562,5.4885,3.5625,5.451,3.537],
       [-66.807,4.098,3.6435,4.116,3.6435,4.03,3.6195]),
    ]
    out=[]
    for a,b in rows:
        def face(r):
            z,x,y,ox,oy,bx,by=r
            iz={-64.9995:-64.9965,-66.3525:-66.306,-66.807:-66.75}.get(z,z)
            return np.array([[x,y,iz],[ox,oy,z],[x,y-.024,iz],[bx,by,z]])
        for side in (1,-1):
            out.append(s.solid(np.r_[face(a),face(b)]*[side,1,1],'Deck Edges',
                                'Build a continuous flush closed stern edge',DECK))
    for i in (11710,11719,11720):
        s.remove(i,'Replace the remaining narrow quarter cap with the continuous matching rim')
    return out

def example(s):
    # Keep the lower hand-built transverse hull. Rebuild the adjacent
    # diagonal wedge with the same three side boundary points and give it
    # a stable eight-vertex representation.
    for i in red:
        p=s.parts[i]
        p.find('color').set('hex',HULL)
        s.groups['Bow Hull'].append(i)
        s.changed[i]='Keep the user-built transverse 701 as regular bow hull'
    # The red wedge belongs to the diagonal of the section; do not flatten
    # its upper surface across the deck or replace it with an overlapping box.
    v,_=R.geom(s.parts[7])
    ext=np.array([v[4],v[0],v[2]])
    if np.linalg.norm(ext[0]-ext[2])<1e-7:
        raise ValueError('The red wedge no longer has its expected three corners')
    # A near-collinear point on the diagonal makes a true left/right pair
    # without remaking the surrounding deck roof.
    parts7=Q.plate(s,ext,ext*M,'Bow Hull',HULL,
                   'Rebuild the red bow wedge as a single transverse 701',s.parts[7])
    if len(parts7)!=1:
        raise ValueError(('Unexpected number of parts in the red wedge',parts7))
    s.remove(7,'Replace the zero-height duplicate red example corners')
    return [6]+parts7

def keepout(v):
    lo,hi=v.min(0),v.max(0)
    if hi[2]>58.82:
        # Two bow bores and the original recessed stowage surfaces extend
        # forward of the native tube. Do not fill through that volume.
        if lo[2]<63.02 and hi[1]>2.670:
            return True
        return False
    if lo[2]<-65.505 and hi[2]>-66.055 and hi[1]>1.250 and lo[1]<3.712:
        return True
    if lo[2]<-66.35 and hi[1]>2.61:
        return True
    # Shaft-pocket shells can have two different exterior heights in the
    # same longitudinal projection. Preserve the actual undercut.
    return lo[2]<-58.60 and hi[2]>-62.22 and hi[1]<-.180 and lo[1]<-1.65

def across_geometry(a, ship_triangles):
    # A transverse core has to stay above the center keel and below the
    # center weather deck, especially at the overhanging ends.
    c=np.asarray(a).reshape(-1,3)
    src=A.T[:,:,[1,0,2]]
    t=ship_triangles[:,:,[1,0,2]]
    p=np.c_[np.full(len(c),.00002),c[:,2]]
    floor=-exterior(p,t,-1)
    raw_floor=-exterior(p,src,-1)
    ceil=exterior(p,src,1)
    floor=np.where(np.isfinite(floor),floor,raw_floor)
    return np.isfinite(floor).all() and np.isfinite(ceil).all() and np.all(
        (c[:,1]>=floor-.001)&(c[:,1]<=ceil+.001))

def remove_candidates(s,ids):
    for i in ids:
        s.remove(i,'Try the compatible native diagonal')
        s.added.pop(i,None)
        s.removed.pop(i,None)

def mirrored_shells(s,group_name):
    # Match actual outward faces, preserving the native triangle diagonal.
    # Reject regions that do not remain the same outside on both sides.
    ids=gs[group_name]
    t=triangles_for(ps,ids)
    accepted=[]
    for i,j,p,q,a,b,ar in pair_candidates(group_name):
        if i not in s.parts or j not in s.parts or keepout(p) or i in OUTBOARD_END:
            continue
        if ar<.0015:
            continue
        if (ps[i].get('ignorePhysics','false'),ps[i].find('armor').attrib)!=(
            ps[j].get('ignorePhysics','false'),ps[j].find('armor').attrib):
            continue
        pp=(p+q*M)*.5
        point_weights=np.array([[.20,.32,.48],[.61,.24,.15],[.14,.62,.24],[.26,.17,.57]])
        local=t[(t[:,:,2].min(1)<=p[:,2].max()+.01)&(t[:,:,2].max(1)>=p[:,2].min()-.01)]
        probes=np.einsum('ij,kjm->kim',point_weights,a).reshape(-1,3)
        port=np.einsum('ij,kjm->kim',point_weights,b).reshape(-1,3)
        ok=True
        for sign,points in ((1,probes),(-1,port)):
            side=exterior(points[:,1:],local,sign)
            if not np.isfinite(side).all() or np.max(abs(side-sign*points[:,0]))>.001:
                ok=False
                break
        if not ok:
            continue
        # The centerline underbody must remain inside the original shell.
        if not across_geometry(probes,local):
            continue
        v=np.r_[pp,pp*M]
        before=s.parts[i]
        try:
            ident=s.solid(v,group_name,'Use one true cross-hull 701 for the matching side panels',instance=i)
            w,f=R.geom(s.parts[ident])
            err=max(local_distance(R.xy_samples(a),w[f]).max(),
                    local_distance(R.xy_samples(b),w[f]).max())
        except ValueError:
            err=np.inf
        if err>.001:
            if s.parts[i] is not before:
                s.place(before,group_name,'Keep the original source diagonal',instance=i)
                s.changed.pop(i,None)
            added=[]
            try:
                for tr in a:
                    added.extend(Q.plate(s,tr,tr*M,group_name,before.find('color').get('hex'),
                               'Use the original nonplanar diagonal between two solid transverse cells',before))
                tr_new=np.concatenate([v[f] for v,f in (R.geom(s.parts[k]) for k in added)])
                err=float(A.H.distance(R.xy_samples(np.concatenate((a,b))),tr_new).max())
            except (ValueError,IndexError):
                err=np.inf
            if err>.001:
                remove_candidates(s,added)
                continue
            s.remove(i,'Replace the warped original side panel with the two transverse side facets')
            s.remove(j,'Replace the opposite panel with the same transverse side facets')
            accepted.append(dict(id=added,paired=j,projected_area=ar,max_m=float(err)))
            continue
        s.remove(j,'Combine the port and starboard hull into one shared 701')
        accepted.append(dict(id=i,paired=j,projected_area=ar,max_m=float(err)))
    return accepted

def merge_around_openings(s,g):
    original=triangles_for(ps,gs[g])
    output=[]
    for i,j,p,q,a,b,ar in pair_candidates(g):
        if i not in s.parts or j not in s.parts or Q.wide(R.geom(s.parts[i])[0]):
            continue
        if g=='Bow Hull':
            if p[:,2].min()>=63.0 or p[:,2].max()<=58.85 or ar<1.0:
                continue
            ranges=[
                (True,[(2,63.02,1)]),
                (True,[(2,63.02,-1),(1,2.670,-1)]),
                (False,[(2,63.02,-1),(1,2.670,1)]),
            ]
        else:
            if i not in {12117,12124,12508,12509,12539,12540}:
                continue
            ranges=[(True,[(2,-65.500,1)]),
                    (False,[(2,-65.500,-1)])]
        local=original[(original[:,:,2].min(1)<p[:,2].max()+.015)&
                       (original[:,:,2].max(1)>p[:,2].min()-.015)]
        cs=[]
        # Work on the actual common faces. Filling the same projected area
        # twice would bring back overlapping skins near the openings.
        if A.H.distance(R.xy_samples(a*M),b).max()>.001:
            continue
        for full,planes in ranges:
            for tri in a:
                for face in Q.faces(Q.clip(tri,planes)):
                    if R.area(face[:,1:])<.00001:
                        continue
                    points=np.r_[face,face.mean(0)[None]]
                    side=exterior(points[:,1:],local,1.)
                    outward=np.isfinite(side).all() and np.max(side-points[:,0])<.003
                    use=full and outward and across_geometry(points,local)
                    cs.append((use,face))
        wide_area=sum(R.area(f[:,1:]) for use,f in cs if use)
        if wide_area<.045:
            continue
        made=[];whole=[]
        try:
            for full,face in cs:
                if full and face[:,0].min()>.0001:
                    row=Q.plate(s,face,face*M,g,s.parts[i].find('color').get('hex'),
                                'Continue the common hull through the clear portion of the section',s.parts[i])
                    made.extend(row)
                    whole.extend(row)
                else:
                    for sign,k in ((1,i),(-1,j)):
                        outside=face*[sign,1,1]
                        inside=outside.copy()
                        depth=.14 if g=='Stern Hull' and i in OUTBOARD_END else .016
                        inside[:,0]-=sign*np.minimum(depth,.45*abs(outside[:,0]))
                        made.extend(Q.plate(s,outside,inside,g,s.parts[k].find('color').get('hex'),
                                    'Retain the shaped local shell at the opening',s.parts[k]))
            tt=np.concatenate([vv[ff] for vv,ff in (R.geom(s.parts[k]) for k in made)])
            if not whole or A.H.distance(R.xy_samples(np.r_[a,b]),tt).max()>.001:
                raise ValueError('The replacement does not preserve the original outer seam')
        except (ValueError,IndexError):
            remove_candidates(s,made)
            continue
        for k in (i,j):
            s.remove(k,'Replace the side skin with through sections plus the port lining')
        output.append({'pair':[i,j],'solids':whole,'pieces':made})
    return output

def finish_stern_end(s):
    updated=[]
    for i in sorted(OUTBOARD_END):
        if i not in s.parts:
            continue
        v,f=R.geom(s.parts[i])
        sign=np.sign(v[:,0].mean())
        _,bit,a,b=R.thickness_axis(v)
        outer=a if v[a,0].mean()*sign>v[b,0].mean()*sign else b
        inside=outer^bit
        shell=f[np.array([set(row)<=set(outer) for row in f])]
        vv=v.copy()
        vv[inside,0]=vv[outer,0]-sign*.16
        vv[inside,1:]=vv[outer,1:]
        col=s.parts[i].find('color').get('hex')
        original=s.parts[i]
        try:
            Q.shape(s,vv,'Stern Hull',i,'Rebuild the stern return below the flush deck rim',col)
            nv,nf=R.geom(s.parts[i])
            if A.H.distance(R.xy_samples(v[shell]),nv[nf]).max()>.001:
                raise ValueError('Native ordering changed the stern end face')
        except ValueError:
            if s.parts[i] is not original:
                s.place(original,'Stern Hull','Keep the existing stern end profile',instance=i)
            continue
        updated.append(i)
    return updated

def close_remaining_sectors(s,g):
    all_shell=triangles_for(s.parts,s.groups[g])
    parts={1:[],-1:[]}
    for i in s.groups[g]:
        p=s.parts[i]
        v,f=R.geom(p)
        if p.get('id')!='701' or Q.wide(v) or keepout(v):
            continue
        sign=int(np.sign(v[:,0].mean()))
        th,axis,_,_=R.thickness_axis(v)
        if not sign or th>.065 or (v[:,0]*sign).min()<.002 or i in OUTBOARD_END:
            continue
        o=R.outer_pair(v,f,axis,sign)
        if o is None:
            continue
        q,tri=o
        points=tri.mean(1)
        if sum(R.area(t[:,1:]) for t in tri)<.001:
            continue
        local=all_shell[(all_shell[:,:,2].max(1)>q[:,2].min()-.005)&
                        (all_shell[:,:,2].min(1)<q[:,2].max()+.005)]
        env=exterior(points[:,1:],local,sign)
        if not np.isfinite(env).all() or max(abs(env-sign*points[:,0]))>.001:
            continue
        if not across_geometry(points,local):
            continue
        t=tri if sign>0 else tri*M
        parts[sign].append((i,q*([sign,1,1]),t,R.xy_samples(t)))
    done=[]
    for i,q,a,probes in parts[1]:
        if i not in s.parts:
            continue
        paint=s.parts[i].find('color').get('hex')
        low=q.min(0)-.001
        high=q.max(0)+.001
        matches=[(j,b,points) for j,w,b,points in parts[-1]
                 if j in s.parts and s.parts[j].find('color').get('hex')==paint and
                 s.parts[i].find('armor').attrib==s.parts[j].find('armor').attrib and
                 s.parts[i].get('ignorePhysics','false')==s.parts[j].get('ignorePhysics','false') and
                 np.all(w>=low) and np.all(w<=high) and A.H.distance(points,a).max()<.001]
        if not matches or A.H.distance(probes,np.concatenate([m[1] for m in matches])).max()>.001:
            continue
        made=[]
        try:
            # Try the native quad first. If the two exact faces disagree
            # only in their internal subdivision, keep the real diagonal.
            cyclic=q[[0,1,3,2]]
            made=Q.plate(s,cyclic,cyclic*M,g,paint,'Close matched outer sectors across the centerline',s.parts[i])
            t=np.concatenate([v[f] for v,f in (R.geom(s.parts[k]) for k in made)])
            error=float(A.H.distance(np.concatenate((probes,*[m[2] for m in matches])),t).max())
            if error>.001:
                remove_candidates(s,made)
                made=[]
                for tr in a:
                    made.extend(Q.plate(s,tr,tr*M,g,paint,'Preserve the native exterior diagonal across the hull',s.parts[i]))
                t=np.concatenate([v[f] for v,f in (R.geom(s.parts[k]) for k in made)])
                error=float(A.H.distance(np.concatenate((probes,*[m[2] for m in matches])),t).max())
            if error>.001:
                raise ValueError('Incompatible mirrored surface')
        except (ValueError,IndexError):
            remove_candidates(s,made)
            continue
        merged=[i]+[m[0] for m in matches]
        for j in merged:
            s.remove(j,'Replace the remaining compatible paper-thin hull sector with a continuous transverse solid')
        done.append(dict(old=merged,new=made,max_m=error))
    return done

def restore_marks(s):
    for i in blue+yellow:
        s.parts[i].find('color').set('hex',prior[i].find('color').get('hex'))
        s.changed[i]='Remove the inspection paint from the repaired hull'
    for i in s.parts:
        if colors.get(i)=='00FF00':
            s.parts[i].find('color').set('hex',prior[i].find('color').get('hex'))
            s.changed[i]='Return the marked foredeck rim to its weather-deck finish'

def main():
    assert A.digest(BASE)==A.digest(LIVE)
    S.INPUT=BASE
    S.OUT=D
    S.MODEL=OUT
    s=S.Ship()
    restore_marks(s)
    result={}
    result['yellow']=yellow_layers(s)
    result['blue']=aft_sections(s)
    result['aft_roof']=aft_roof(s)
    result['red']=example(s)
    for i in sorted(REMOVE_FINS):
        s.remove(i,'Delete the paired protruding blades shown in the screenshot')
    result['through']={g:mirrored_shells(s,g) for g in ('Bow Hull','Stern Hull')}
    result['around_openings']={g:merge_around_openings(s,g) for g in ('Bow Hull','Stern Hull')}
    result['stern_end']=finish_stern_end(s)
    result['blade_removals']=sorted(REMOVE_FINS)
    from foundation_v21 import replace_foundation
    result['foundation_removed']=replace_foundation(s)
    result['last_sectors']={g:close_remaining_sectors(s,g) for g in ('Bow Hull','Stern Hull')}
    s.finish()
    s.ship.set('description','Grozovoi V21 | shared transverse hull, stern sheer and forebody curvature')
    A.ET.ElementTree(s.root).write(OUT,encoding='utf-8',xml_declaration=True)
    result.update(input=A.digest(BASE),output=A.digest(OUT),parts=len(s.parts))
    (D/'Build.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print('build',len(s.parts),len(result['yellow']),len(result['blue']['ids']),{g:len(x) for g,x in result['through'].items()},A.digest(OUT))

if __name__=='__main__':main()

