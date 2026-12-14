"""Fit the guard skins to the face-normal gauge of the stock 1557 guard."""
from pathlib import Path
from collections import defaultdict
from itertools import combinations
import hashlib, json, sys, xml.etree.ElementTree as ET
import numpy as np
from shapely.geometry import MultiPoint
from shapely.geometry.polygon import orient as ccw
from shapely.ops import unary_union
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
LAST=ROOT/'work'/'工作07_5000'
sys.path[:0]=[str(Path.home()/'.codex/skills/navalart-native-shipwright/scripts'),str(LAST)]
import native_geometry as ng
from orientation import forward_score, orient
SOURCE=HERE.parent/'upper/upper.na'
stock=np.load(LAST/'funnels/stock.npz')['1557']
tree=ET.parse(SOURCE);ship=tree.find('ship');parts={int(e.get('instanceId')):e for e in ship.findall('part')}
stock_ids=[43156,43165,43320,43329]
stock_points=stock.reshape(-1,3)
rad=np.linalg.norm(stock_points[:,[0,2]],axis=1)
gauge=(np.median(rad[rad>1.49])-np.median(rad[rad<1.49]))*abs(float(parts[43156].find('scale').get('x')))*np.cos(np.pi/24)
faces=[np.unique(ng.F[k:k+2]) for k in range(0,12,2)]
axes=[4,1,2] # opposite sides in the 701 corner indexing
regs={}; nodes=[]; bynode=defaultdict(list); groups=defaultdict(list)
raw={}

def at(i):
    return ng.mesh(parts[i])[0]

def cluster(p):
    for k,q in enumerate(nodes):
        if np.linalg.norm(p-q)<.00018:return k
    nodes.append(p.copy());return len(nodes)-1

def reg(i, face, role):
    v=at(i);idx=list(map(int,face));axis=next(ax for ax in axes if all((k^ax) not in idx for k in idx))
    links=[]
    for a in idx:
        b=a^axis
        sides=sorted(c for c in idx if (a^c) in axes)
        p=v[a];n=np.cross(v[sides[0]]-p,v[sides[1]]-p)
        n=n/np.linalg.norm(n)
        if n@(v[b]-p)<0:n=-n
        num=cluster(p);links.append((a,b,num,n))
        bynode[num].append((i,a,b,n))
    raw[i]=v;regs[i]=links;groups[role].append(i)

def by_points(i, refs, role):
    v=at(i)
    d=np.linalg.norm(v[:,None,:]-np.array(refs)[None,:,:],axis=2).min(1)
    idx=np.flatnonzero(d<.00015);assert len(idx)==4 and any(set(idx)==set(f) for f in faces),(i,d,idx)
    reg(i,idx,role)

def extremal(i,axis,sign,role):
    v=at(i)
    axis=np.array(axis);axis=axis/np.linalg.norm(axis)
    # Select the two skins by their near-parallel normals, then choose the requested one.
    def score(k):
        ids=faces[k];a,b,c,d=v[ids]
        n=np.cross(b-a,c-a);return abs(axis@n/max(np.linalg.norm(n),1e-20))
    k=max(range(6),key=score);keys=[k,k^1]
    face=max(keys,key=lambda k:sign*float((v[faces[k]]@axis).mean()))
    reg(i,faces[face],role)

def deckedge():
    foot=[]
    for i in range(12334,12350):foot.append(MultiPoint(at(i)[:,[0,2]]).convex_hull)
    deck=unary_union(foot).buffer(.000017,join_style=2).buffer(-.000017,join_style=2).simplify(.000025)
    return np.asarray(ccw(max(getattr(deck,'geoms',[deck]),key=lambda p:p.area),sign=1).simplify(.024).exterior.coords)[:-1]
def off(r,x):
    a=r-np.roll(r,1,axis=0);a=a/np.linalg.norm(a,axis=1)[:,None]
    n=a[:,[1,0]]*[-1,1];n1=np.roll(n,-1,axis=0)
    return r+x*(n+n1)/np.maximum(.04,1+(n*n1).sum(1))[:,None]
def points(r,y):
    return np.c_[r[:,0],np.full(len(r),y),r[:,1]]
coord=deckedge();outer=off(coord,-.006);flare=off(coord,-.118)
refs=np.r_[points(outer,27.579),points(outer,29.054),points(flare,29.194)]
for i in range(62015,62061):by_points(i,refs,'tower parapet and flared cap')

# Aft outer vertices are indexed by source station, including the intentional asymmetric end stop.
for sid,sign in enumerate([-1,1]):
    for sec,(lo,hi,index) in enumerate([
        ([(1.5165,-34.455),(3.744,-34.455),(3.744,-32.3205),(5.097,-28.1265)],[(1.5165,-34.656),(3.9435,-34.656),(3.9435,-32.358),(5.2965,-28.167)],42013),
        ([(5.289,-27.534),(6.003,-25.32),(6.003,-22.3185),(4.5,-20.319),((1.683 if sign==-1 else -1.083),-20.319)],[(5.4885,-27.576),(6.204,-25.3635),(6.204,-22.251),(4.6065,-20.118),((1.683 if sign==-1 else -1.083),-20.118)],42019)]):
        lo=np.array(lo)*[sign,1];hi=np.array(hi)*[sign,1]
        refs=np.r_[points(lo,12.578),points(lo,13.9755),points(hi,14.181)]
        for j in range(2*(len(lo)-1)):by_points(index+sid*14+j,refs,'aft platform guard and flared cap')

# On the large bridge the deck substrate meets the inner face. Keep that seam fixed.
si=[(7.479,30.68),(7.479,32.71248),(7.581,32.75448),(7.581,39.07922),(7.44497,39.65957),(3.4849,46.628)]
up=[(7.55799,39.723802),(3.56055,46.758002)]
for i in range(30025,30039):
    low=np.concatenate([np.array(si)*[s,1] for s in [-1,1]])
    high=np.concatenate([np.array(up)*[s,1] for s in [-1,1]])
    by_points(i,np.r_[points(low,14.979),points(low,16.18),points(high,16.34)],'bridge outer gallery and flared cap')

# Keep the wing's continuous inboard edge, to meet the straight return at z=30.680.
outer0=np.array([[5.508,26.658],[6.13,26.78],[6.68,27.06],[7.13,27.50],[7.429,28.055],[7.5,28.68],[7.529,30.68]])
outer1=np.array([[5.508,26.658],[6.132,26.757],[6.696,27.045],[7.143,27.49],[7.430,28.054],[7.528,28.678],[7.529,30.68]])
inn1=np.array([[5.506,26.679],[6.126,26.776],[6.684,27.06],[7.126,27.502],[7.410,28.06],[7.507,28.68],[7.479,30.68]])
for s,idx in [(-1,31000),(1,31006)]:
    refs=np.r_[points((outer0+inn1-outer1)*[s,1],15.178),points(inn1*[s,1],15.778)]
    for i in range(idx,idx+6):by_points(i,refs,'bridge curved wing guard')

# These long guards run from the two wing lobes to the observation cabin. The archived
# panels leave 43 mm and 16 mm missing at former station cuts, despite sharing one outer plane.
wingmid=([12077,12080,12085,12089,12093],[12079,12082,12088,12092,12094])
wing_origin=np.array([5.235,27.6015]);wing_end=np.array([3.0015,31.695])
wing_tan=wing_end-wing_origin;wing_norm=np.array([-wing_tan[1],wing_tan[0]])/np.linalg.norm(wing_tan)
for side,chain in zip([-1,1],wingmid):
    for i in chain:
        v=at(i);xz=v[:,[0,2]]*[side,1]
        exterior=np.flatnonzero(np.abs((xz-wing_origin)@wing_norm)<.00015)
        assert len(exterior)==4
        reg(i,exterior,'observation gallery guard')
# The narrow passage has a square butt at its end. Its two sections share the closed inner corner.
for i in [30135,30161]:extremal(i,[1,0,0],-np.sign(at(i)[:,0].mean()),'passage inner coaming')
for i in [30136,30162]:extremal(i,[0,0,1],1,'passage end windscreen')

# Preserve the inboard/back face of the forecastle wave guard where the support feet already meet it.
for i in range(10144,10160):
    reg(i,faces[1],'forecastle breakwater')

# The two low cheek plates alongside each native curved guard share its height and open upper edge.
for i in [43160,43162,43169,43171,43324,43326,43333,43335]:
    cz=16.2405 if i<43200 else -13.3155
    extremal(i,[0,0,1],np.sign(at(i)[:,2].mean()-cz),'searchlight guard side returns')

def planes_at(k):
    data=bynode[k]
    A=np.array([r[3] for r in data]);b=np.full(len(A),gauge)
    # Retain the existing baseline and top elevation whenever the bend allows it.
    # At wall/flare junctions the offset sheet intersections lie at a different height.
    lvl=np.r_[A,[[0,1,0]]];rhs=np.r_[b,0.]
    shift,_,_,_=np.linalg.lstsq(lvl,rhs,rcond=.00001)
    if np.max(np.abs(A@shift-b))>.000035:
        shift=np.linalg.lstsq(A,b,rcond=.00001)[0]
    if np.linalg.norm(shift)>.32:raise ValueError(('unstable miter',k,shift,data))
    return nodes[k]+shift

allshifts={k:planes_at(k) for k in bynode}
newvals={}
for i,links in regs.items():
    new=raw[i].copy()
    for a,b,k,n in links:
        new[a]=nodes[k]
        new[b]=allshifts[k]
    # An open butt on a flat wall stays on its original end plane.
    if i in (31005,31011):
        ends=np.isclose(raw[i][:,2],30.68)
        new[ends,2]=30.68
        for a,b,k,n in links:
            if ends[a]:new[b,0]=np.sign(new[a,0])*(7.479+gauge)
    newvals[i]=new

# Keep the exterior wing endpoints at the source platform's ends; snap the old internal
# station cuts to their midpoint on the original straight line. Matching cut faces share x and y limits.
for side,chain in zip([-1,1],wingmid):
    z_pairs=[(raw[i][:,2].min(),raw[i][:,2].max()) for i in chain]
    stations=[z_pairs[0][0],*[(a[1]+b[0])/2 for a,b in zip(z_pairs,z_pairs[1:])],z_pairs[-1][1]]
    for idx,i in enumerate(chain):
        for a,b,_,_ in regs[i]:
            end=int(abs(raw[i][a,2]-z_pairs[idx][1])<.001)
            z=stations[idx+end];x=wing_origin[0]+(z-wing_origin[1])*wing_tan[0]/wing_tan[1]
            newvals[i][a,[0,2]]=[side*x,z]
            newvals[i][b,[0,2]]=[side*(x+gauge/wing_norm[0]),z]

def rewrite(part,v):
    q=ng.make_vertex_hull(int(part.get('instanceId')),v,decimals=8)
    for tag in ('position','rotation','scale','vertexData'):part.find(tag).attrib=q.find(tag).attrib.copy()

def verify(path):
    pp={int(p.get('instanceId')):p for p in ET.parse(path).find('ship').findall('part')}
    mm=[];gaps=[];records={};saved={};outside=[];rays=[];miter_misses=[]
    for i,data in regs.items():
        v,f=ng.mesh(pp[i]);saved[i]=v;norm,dz=forward_score(v);vol=ng.volume(v,f);assert min(norm,dz,vol)>0,(i,norm,dz,vol)
        thick=[]
        for a,b,k,n in data:thick.append(float(n@(v[b]-v[a])));outside.append(float(np.linalg.norm(v[a]-raw[i][a])))
        mm.extend(thick);records[i]=[min(thick),max(thick)]
        # Cast against actual saved NA triangulation, independently of construction normals.
        anchor={a for a,b,k,n in data};opposite={b for a,b,k,n in data}
        inner=v[[tri for tri in f if set(tri)<=opposite]]
        for tr in v[[tri for tri in f if set(tri)<=anchor]]:
            norm=np.cross(tr[1]-tr[0],tr[2]-tr[0]);norm/=np.linalg.norm(norm)
            if (inner.mean((0,1))-tr.mean(0))@norm<0:norm=-norm
            for bary in [[1/3]*3,[.6,.2,.2],[.2,.6,.2],[.2,.2,.6]]:
                hit=ng.ray_hits(np.array(bary)@tr,norm,inner)
                if len(hit):rays.append(float(min(hit)))
                else:miter_misses.append(i)
    # These four short miters project some locations outside the finite opposing polygon.
    assert set(miter_misses)<={12093,12094,62051,62057}
    assert max(abs(d-gauge) for d in rays)<.001
    for k,ls in bynode.items():
        for (i,a,b,_),(j,c,d,_) in combinations(ls,2):
            if i!=j:gaps.extend([np.linalg.norm(saved[i][a]-saved[j][c]),np.linalg.norm(saved[i][b]-saved[j][d])])
    for chain in wingmid:
        for i,j in zip(chain,chain[1:]):
            v=saved[i];w=saved[j];ends=v[v[:,2]>v[:,2].max()-.000001]
            gaps.extend(min(np.linalg.norm(w-p,axis=1)) for p in ends)
    for i in stock_ids:
        p=pp[i];sc=np.array([float(p.find('scale').get(a)) for a in 'xyz']);assert abs(abs(sc[0])-abs(sc[2]))<1e-7
        pts=stock_points*sc;rr=np.linalg.norm(pts[:,[0,2]],axis=1);tol=(np.median(rr[rad>1.49])-np.median(rr[rad<1.49]))*np.cos(np.pi/24);mm.append(float(tol))
    return dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),source=file_name(SOURCE),parts=len(pp),gauge_m=gauge,corner_normal_thickness_range_m=list(map(float,[min(mm),max(mm)])),max_target_error_m=max(abs(x-gauge) for x in mm),anchor_point_max_shift_m=max(outside),shared_comparisons=len(gaps),max_shared_corner_error_m=max(gaps),groups=dict(groups),native_curved_guard_ids=stock_ids,layer_ranges=records,changed_701=len(regs),skin_normal_ray_hits=len(rays),skin_normal_ray_range_m=[min(rays),max(rays)],miter_ray_exits=len(miter_misses))
def file_name(path): return str(path.relative_to(ROOT))
if __name__=='__main__':
    for i,new in newvals.items():rewrite(parts[i],new)
    tmp=HERE/'candidate_v2.na';ET.indent(tree,space='  ');tree.write(tmp,encoding='utf-8')
    result=verify(tmp); print({k:v for k,v in result.items() if k not in ('groups','layer_ranges')})
    print('extremes',sorted(result['layer_ranges'].items(),key=lambda t:-max(abs(q-gauge) for q in t[1]))[:9])
    assert result['max_shared_corner_error_m']<=.001 and result['max_target_error_m']<=.001
    tmp.replace(HERE/'branch.na')
    (HERE/'report.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
