from live_diff import *
from probe import vec
from survey_side import clip, bank
from collections import Counter,defaultdict
from copy import deepcopy
from math import ceil
import re,json

INPUT=D/'user_v21_uploaded.na'
OUT=ROOT/'outputs/Petropavlovsk_V22_Marked_Deflectors.na'
EXPECTED='eae9d882d57ddfc1d267c079b79d34657bd6dbf4d7aab029b4d5eea5ccb76ab8'
YELLOW=[17771,17777,17783,17789,17795]
GREEN_UP=list(range(15677,15688))
GREEN_MID=[[659,658],[15666,15675]]
GREEN_DECK={15968,17360,*range(17365,17371)}
RED=[15688,15689,15690,15691,15692,16]
COLOR='81919A'
RISE=23.1405,23.2395,23.34,23.4405
RAIL_COLOR='7F909A'

def unit(v):return v/np.linalg.norm(v)
def xz(x,y):return np.insert(np.asarray(x,float),1,y,axis=1)
def brick(a,b,c,d,y0,y1):
    return np.concatenate((xz(a,y0),xz(b,y0),xz(c,y1),xz(d,y1)))

def signed_order(v):
    return v if ng.volume(v,ng.F)>0 else v[[1,0,3,2,5,4,7,6]]

def part_color(p):
    return p.find('color').get('hex')

def offset_path(outer,normals,dist,ends=None):
    path=np.empty_like(outer)
    path[0]=outer[0]+normals[0]*dist
    path[-1]=outer[-1]+normals[-1]*dist
    for i in range(1,len(outer)-1):
        path[i]=outer[i]+np.linalg.solve(normals[i-1:i+1],np.full(2,dist))
    if ends is not None:
        for i,axis in zip((0,-1),ends):
            normal=normals[0] if i==0 else normals[-1]
            path[i]=outer[i]+axis*(dist/(axis@normal))
    return path

def route(by,ids,center):
    """Order adjacent marked prisms and identify the original deck side of each."""
    prev=None
    inner=[];outer=[];orient=[]
    for j,i in enumerate(ids):
        v,_=ng.mesh(by[i])
        v=np.unique(v[np.isclose(v[:,1],v[:,1].min(),rtol=0,atol=1e-5)][:,[0,2]],axis=0)
        assert len(v)==4,(i,v)
        _,_,basis=np.linalg.svd(v-v.mean(0))
        tangent=basis[0]
        if j==0:
            nxt,_=ng.mesh(by[ids[1]])
            other=nxt[:,[0,2]].mean(0)
        else:
            other=v.mean(0)*2-prev
        if (other-v.mean(0))@tangent<0:tangent=-tangent
        if np.ptp(v@tangent)<.21 and len(ids)>2:
            # At short transition facets the cross-wall diagonal can dominate SVD.
            possible=[]
            for edge in [(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)]:
                q=unit(v[edge[1]]-v[edge[0]])
                if abs(q@tangent)>.65:possible.append((abs(q@tangent),q))
            if possible:tangent=max(possible,key=lambda q:q[0])[1]*np.sign(max(possible,key=lambda q:q[0])[1]@tangent)
        n=np.array([-tangent[1],tangent[0]])
        if (center-v.mean(0))@n<0:n=-n
        order=v[np.argsort(v@tangent)]
        ba=np.asarray([p[np.argsort(p@n)] for p in (order[:2],order[2:])])
        if j and np.linalg.norm(outer[-1]-ba[0,0])>.035:
            # Whole connected face identifies the correct two points even at short bevels.
            nodes=np.asarray([outer[-1],inner[-1]])
            distance=np.linalg.norm(nodes[:,None,:]-v[None,:,:],axis=2)
            ind=np.argmin(distance,axis=1)
            if len(set(ind))!=2 or max(distance[range(2),ind])>.035:
                raise ValueError((i,ba,nodes,v))
            rem=np.asarray([p for k,p in enumerate(v) if k not in set(ind)])
            ba=np.stack((v[ind],rem[np.argsort(rem@n)]))
        if j:
            err=np.linalg.norm(np.asarray([outer[-1],inner[-1]])-ba[0],axis=1).max()
            assert err<.035,(i,err)
            outer[-1]=(outer[-1]+ba[0,0])/2
            inner[-1]=(inner[-1]+ba[0,1])/2
        else:
            outer.append(ba[0,0]);inner.append(ba[0,1])
        outer.append(ba[1,0]);inner.append(ba[1,1]);orient.append(n)
        prev=ba[0].mean(0)
    outer=np.asarray(outer);inner=np.asarray(inner)
    delta=np.diff(outer,axis=0)
    normals=np.array([unit(np.array([-v[1],v[0]])) for v in delta])
    normals*=np.sign(np.einsum('ij,ij->i',normals,(inner[:-1]+inner[1:]-outer[:-1]-outer[1:])/2))[:,None]
    return outer,inner,normals

def upper_rails(by):
    # Exact shared inside/outside vertices from the colored save. At the first
    # and last connection the new rails start at the same two faces as the red strip.
    outer,inside,normals=route(by,GREEN_UP,[0,10.])
    return outer,inside,normals

def build():
    source_bytes=INPUT.read_bytes()
    assert sha256(source_bytes).hexdigest()==EXPECTED
    assert sha256((D/'user_v21_snapshot.na').read_bytes()).hexdigest()==EXPECTED
    _,ship,old,old_groups=read_parts(INPUT)
    _,_,prev,_=read_parts(BASE)
    assert [i for i in old if part_color(old[i])=='D9AE2E']==YELLOW
    assert {i for i,p in old.items() if part_color(p)=='00FF00'}==set(GREEN_UP)|set(sum(GREEN_MID,[]))|GREEN_DECK
    assert all(part_color(old[i])=='FF0000' for i in RED)
    replace={}
    remove=set(GREEN_UP)|set(sum(GREEN_MID,[]))
    added={}
    trace={}
    groupadd=defaultdict(list)
    ni=max(old)+1

    def solid(v,kind,ids,hexcode=COLOR):
        nonlocal ni
        v=signed_order(np.asarray(v))
        assert ng.convex_error(v,ng.F)<.0008,(kind,ng.convex_error(v,ng.F),v.round(6))
        p=ng.make_vertex_hull(ni,v,color=hexcode,gloss=0,armor=8,physics=False,decimals=8)
        added[ni]=p;trace[ni]=kind
        for g in ids:groupadd[g].append(ni)
        ni+=1
        return ni-1

    def cylinder(a,b,r,kind,members):
        nonlocal ni
        p=ng.make_round_hull(ni,np.asarray(a),r,np.asarray(b),r,color=RAIL_COLOR,gloss=0,armor=8,physics=False,decimals=8)
        added[ni]=p;trace[ni]=kind
        for g in members:groupadd[g].append(ni)
        ni+=1
        return ni-1

    def inherit(i):
        return {k for k,x in old_groups.items() if i in x}

    def restyle(i,world,color=COLOR):
        oldpart=deepcopy(old[i])
        q=ng.make_vertex_hull(i,world,color=color,gloss=0,armor=8,physics=False,decimals=8)
        for k in ('vertexData','position','rotation','scale'):
            a=oldpart.find(k)
            a.attrib.clear()
            a.attrib.update(q.find(k).attrib)
        oldpart.find('color').set('hex',color)
        replace[i]=oldpart
        return oldpart

    def fixed_color(i):
        q=deepcopy(old[i]);q.find('color').attrib.clear();q.find('color').attrib.update({'hex':'687C88','gloss':'0'})
        replace[i]=q

    for i in GREEN_DECK:fixed_color(i)
    for i in YELLOW:
        live_wall,_=ng.mesh(old[i])
        v,f=ng.mesh(prev[i])
        assert np.max(abs(v-live_wall))<.000025
        first=v.copy()
        first[[0,1,4,5]]=(v[[0,1,4,5]]+v[[2,3,6,7]])/2
        restyle(i,first)
        # Carry the narrower seam through the short shoulder while locking the
        # outer bend on the same original OBJ outline and support attachment.
        old_shoulder,_=ng.mesh(old[i+1])
        sv,_=ng.mesh(prev[i+1])
        assert np.max(abs(sv-old_shoulder))<.000025
        sv[:4]=first[[4,5,6,7]]
        # Maintain the original flared shoulder's inboard edge at the top.
        restyle(i+1,sv)
    yellow_bottom=ng.mesh(replace[17795])[0]
    yellow_width=abs(yellow_bottom[0,0]-yellow_bottom[2,0])
    assert abs(yellow_width-.05025)<1e-8

    rail_audit=[]
    def build_rails(path,inner,ids,zbase,height):
        centers=(path+inner)/2
        forks={}
        for j,i in enumerate(ids):
            segment=slice(j,j+2)
            member=inherit(i)
            a,b=centers[segment]
            distance=np.linalg.norm(b-a)
            assert distance>.08,(i,path)
            foot=solid(brick(inner[segment],path[segment],inner[segment],path[segment],zbase-.046,zbase),
                       'railing_footing',member)
            number=max(1,ceil(distance/.90))
            for k,u in enumerate(np.linspace(0,1,number+1)):
                if (j>0 and k==0) or (distance<.23 and k==0):continue
                xyz=a+(b-a)*u
                node=cylinder([xyz[0],zbase-.011,xyz[1]],[xyz[0],zbase+height,xyz[1]],.024,'railing_post',member)
                forks[(j,k)]=node
                rail_audit.append((node,foot))
            for raise_by,r in [(height,.019),(.64*height,.013),(.32*height,.013)]:
                aa=np.insert(a,1,zbase+raise_by-r)
                bb=np.insert(b,1,zbase+raise_by-r)
                tangent=unit(bb-aa)
                cylinder(aa-.012*tangent,bb+.012*tangent,r,'railing_bar',member)
        return centers

    gp,gi,gn=upper_rails(old)
    upper_centers=build_rails(gp,gi,GREEN_UP,22.0855,1.10)
    for ids in GREEN_MID:
        sign=np.sign(ng.mesh(old[ids[0]])[0][0,0])
        a,b,n=route(old,ids,np.array([sign*1.79,9.6]))
        build_rails(a,b,ids,17.5855,.94)
    # The extra marked pieces at the rear platform are its horizontal deck
    # trim. Their complete surface continues to support the adjacent landing.

    ext,red_inner,n=route(old,RED,[0,7.])
    assert len(ext)==7
    # The original red-to-green edge controls the cut planes at the ends.
    end_axes=(unit(red_inner[0]-ext[0]),unit(red_inner[-1]-ext[-1]))
    projected=.145
    ext=offset_path(ext,n,-projected,end_axes)
    baserun=.056+projected
    wide=offset_path(ext,n,0.,end_axes)
    tuck=offset_path(ext,n,.051,end_axes)
    in0=offset_path(ext,n,.021,end_axes)
    in1=offset_path(ext,n,.072,end_axes)
    backing=offset_path(ext,n,baserun,end_axes)
    rear=offset_path(ext,n,baserun+yellow_width,end_axes)
    lip=offset_path(ext,n,baserun-.099,end_axes)
    liprear=offset_path(ext,n,baserun-.099+yellow_width,end_axes)
    lowest=21.9755
    platform=22.0885
    shoulder=23.2575
    lip_y=23.4375

    pairs=[]
    hull=[]
    folds=[]
    stanchions=[]
    for j,i in enumerate(RED):
        edge=slice(j,j+2)
        group=inherit(i)|{'4','9'}
        # Reuse the marked instance as the backing wall. Its thickness follows
        # the measured yellow wall, and matching offets meet at every miter.
        v=signed_order(brick(rear[edge],backing[edge],rear[edge],backing[edge],lowest,shoulder))
        restyle(i,v)
        shelf=solid(brick(backing[edge],wide[edge],backing[edge],wide[edge],lowest,platform),'large_shelf',group)
        shoulder_id=solid(brick(rear[edge],backing[edge],liprear[edge],lip[edge],shoulder,lip_y),'large_wall_fold',group)
        hull.append((shelf,shoulder_id))
        pairs.append((i,shoulder_id))
        outs=(wide,tuck,tuck,wide)
        ins=(in0,in1,in1,in0)
        f=[]
        for k in range(3):
            f.append(solid(brick(ins[k][edge],outs[k][edge],ins[k+1][edge],outs[k+1][edge],RISE[k],RISE[k+1]),
                           'large_deflector',group))
        folds.append(f)
        pairs.extend(zip(f,f[1:]))
        # Each normal rib follows that same cross section. The tapered outer
        # tip terminates inside the fold, and the root stays in the rear wall.
        delta=ext[j+1]-ext[j]
        L=np.linalg.norm(delta)
        no=ceil(L/.71)
        stations=[(m+.5)/no for m in range(no)]
        if j==0: stations.insert(0,.016/L)
        if j==len(RED)-1: stations.append(1-.016/L)
        for u in stations:
            tangent=unit(delta)
            foot_point=ext[j]+u*delta
            def point(seq):return foot_point+n[j]*((seq[j]-ext[j])@n[j])
            yrows=[platform,*RISE[:3],23.4195]
            outer_tip=[point(in0)+(-.004)*n[j],point(in0)+(-.004)*n[j],
                       point(in1)+(-.004)*n[j],point(in1)+(-.004)*n[j],
                       point(in0)+(.007)*n[j]]
            roots=[point(backing)+n[j]*.006]*3
            roots.append(point(backing)+n[j]*(.006+.099*(RISE[2]-shoulder)/(lip_y-shoulder)))
            roots.append(point(backing)+n[j]*(.006+.099*(yrows[-1]-shoulder)/(lip_y-shoulder)))
            # Split at the inner shoulder break if it lies in the next interval.
            a=(shoulder-RISE[1])/(RISE[2]-RISE[1])
            yrows.insert(3,shoulder)
            outer_tip.insert(3,(1-a)*outer_tip[2]+a*outer_tip[3])
            roots.insert(3,point(backing)+n[j]*.006)
            line=lambda p:np.array([p-tangent*.0105,p+tangent*.0105])
            ids=[]
            for k in range(len(yrows)-1):
                pts=brick(line(roots[k]),line(outer_tip[k]),line(roots[k+1]),line(outer_tip[k+1]),yrows[k],yrows[k+1])
                ids.append(solid(pts,'large_rib',group))
            stanchions.append((j,u,ids))
            pairs.extend(zip(ids,ids[1:]))
    for j in range(len(RED)-1):
        pairs.append((RED[j],RED[j+1]))
        pairs.extend(zip(folds[j],folds[j+1]))
        pairs.extend(zip(hull[j],hull[j+1]))
    # Maintain the existing target and all unknown file fields byte-for-byte.
    final=splice(source_bytes,replace,remove,added,groupadd,ship)
    OUT.write_bytes(final)
    _,newship,new,new_groups=read_parts(OUT)
    assert set(new)==set(old)-remove|set(added)
    assert dict(newship.attrib)==dict(ship.attrib)
    assert all(s(new[i])==s(old[i]) for i in old.keys()-replace.keys()-remove)
    assert all(new_groups[k]==old_groups[k]-remove|set(groupadd.get(k,())) for k in old_groups)
    assert all(part_color(new[i])!='00FF00' for i in new),[i for i in new if part_color(new[i])=='00FF00']
    from v22_verify import verify
    validation=verify(old,new,replace,added,trace,pairs,rail_audit,stanchions,ext,red_inner,n,backing,wide,lip,folds,baserun)
    validation.update(base_sha=EXPECTED,final_sha=sha256(final).hexdigest(),base_count=len(old),final_count=len(new),added=dict(Counter(trace.values())),
                      removed=sorted(remove),updated=sorted(replace),backing_plate_standard_m=yellow_width,
                      regular_large_ribs=len(stanchions),new_ids={k:v for k,v in trace.items()})
    (D/'v22_verification.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in validation.items() if k not in ('new_ids',)},indent=2))
    assert sha256(LIVE.read_bytes()).hexdigest()==EXPECTED

def splice(content,replace,remove,added,groups,ship):
    eol=b'\r\n' if b'\r\n' in content[:2048] else b'\n'
    node=lambda p: b'    '+ET.tostring(deepcopy(p),encoding='utf-8').strip().replace(b'\r\n',b'\n').replace(b'\n',eol)+eol
    start = b'    <part '
    end = b'    </part>' + eol
    changed=set()
    chunks=content.split(start)
    for j, tail in enumerate(chunks[1:],1):
        head=tail.splitlines()[0]
        i=int(re.search(rb'\binstanceId="(\d+)"',head)[1])
        if i not in remove and i not in replace:
            chunks[j]=start+tail
            continue
        part_begin=tail.index(end)+len(end)
        chunks[j]=(node(replace[i]) if i in replace else b'')+tail[part_begin:]
        changed.add(i)
    payload=b''.join(chunks)

    assert changed==remove|set(replace),(changed,remove|set(replace))
    def group(m):
        raw=m.group()
        k=re.search(rb'\bhotkey="(\d+)"',raw)[1].decode()
        attr=re.search(rb'\bids="([^"]*)"',raw)
        source=attr[1].decode().split(',')
        ids=[i for i in source if i and int(i) not in remove]+[str(i) for i in groups.get(k,())]
        pri=re.search(rb'\bprimary="(\d+)"',raw)
        assert not pri or int(pri[1]) not in remove
        return raw[:attr.start(1)]+','.join(ids).encode()+raw[attr.end(1):]
    payload=re.sub(rb'<group(?=\s)[^>]+?/>',group,payload)
    anchor=b'    <partGroups>'
    assert payload.count(anchor)==1
    return payload.replace(anchor,b''.join(node(p) for p in added.values())+anchor,1)

if __name__=='__main__':build()









