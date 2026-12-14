from collections import Counter
from copy import deepcopy
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'gw96_v4'))
import refit as v4
from study import load, render
from build import F, JAC, JAC_SIGN, native, normals, np, serialize, sha
from orthogonal import SourceHull, cut, f32_world
from scipy.optimize import linprog
from scipy.sparse import coo_matrix, csr_matrix, vstack
from scipy.spatial import cKDTree
from shapely.geometry import Polygon
from verify import surface_nearest

INPUT=D/'input.na'
OUTPUT=D/'candidate.na'
SOURCE=v4.SOURCE_OBJ
PAINT='65727B'
WOOD='675B4A'
MIRROR=np.array([-1,1,1])
NEW_CHINE=set(range(2598,2651))|{2461,2481}
NEW_CROWN={2462,2463,2464,2465,2482,2483,2484,2485}


def rebuilt_bow(old):
    v4.orthogonal.SOURCE=SOURCE
    src=SourceHull()
    _,v,_=load(v4.INPUT)
    b=v4.Bow(src,v,v4.RedChine(src,v))
    stations=[100.1,102.,b.stem_base]
    skin=np.array([b.hull_ring(s) for s in stations])
    cap=np.array([b.deck_ring(s) for s in stations])
    # The recovered rails are shared with the waterline and accepted forebody.
    assert np.linalg.norm(old[2598][6]-skin[0,15])<.00002
    side=[]
    for a,c in zip(skin,skin[1:]):
        keys=[15,16,17,18,23]
        side.extend(p.vertices for p in v4.bands(a[keys],c[keys],'Stem plate'))
    crown=[]
    for k in range(2):
        top0,top1=cap[k][[0,-1]],cap[k+1][[0,-1]]
        base0,base1=skin[k,-1],skin[k+1,-1]
        ring0=np.array([base0*[0,1,1],base0])
        ring1=np.array([base1*[0,1,1],base1])
        q=v4.roof_panel(top0,top1,ring0,ring1,'Bow crown').vertices
        crown.extend([q,q[[1,0,3,2,5,4,7,6]]*MIRROR])
    return side,crown,skin,cap


def deck_triangles(v):
    t=v[:,F].reshape(-1,3,3)
    n=normals(t)
    return t[n[:,1]>.94*np.linalg.norm(n,axis=1)]


def roof_zone(t,lo,hi):
    return t[(t[:,:,1].min(1)>=lo)&(t[:,:,1].max(1)<=hi)]


def clean_profile(t,z):
    q=cut(t,float(z)).reshape(-1,2)
    if not len(q):
        q=cut(t,float(z)+2e-6).reshape(-1,2)
    assert len(q),z
    return q


def main_axes(caps,roof):
    nodes={}
    for q in caps:
        for top in (q[:2],q[4:6]):
            for x,y,z in top:
                key=round(float(z),4)
                nodes.setdefault(key,[]).append((float(x),float(y),float(z)))
    result=[]
    for key,a in sorted(nodes.items()):
        points=np.array(a)
        width=max(abs(points[:,0]))
        if key>106.7:
            if result[-1][0]==106.65:
                continue
            z=106.65
            width=max(abs(clean_profile(roof,z)[:,0]))
            split=0.
        else:
            z=float(np.median(points[:,2]))
            candidates=abs(points[(abs(points[:,0])>.002)&(abs(points[:,0])<width-.005),0])
            split=float(np.median(candidates)) if len(candidates) else 0.
        rim=width-min(.24,.20*width)
        result.append((z,rim,split))
    return result


def deck_grid(setup):
    keys=[]
    tiles=[]
    for stations,widths,grids,label in setup:
        indices=[]
        for z,w,cutpoints in zip(stations,widths,grids):
            ring=[]
            for p in cutpoints:
                x=p*w
                coord=(float(x),float(z))
                if coord not in keys:
                    keys.append(coord)
                ring.append(keys.index(coord))
            indices.append(ring)
        for r,s in zip(indices,indices[1:]):
            if len(r)!=len(s):
                raise ValueError('Shared deck bands must have the same width grid')
            for k in range(len(r)-1):
                tiles.append(([r[k],r[k+1],s[k+1],s[k]],label))
    return np.array(keys),tiles


def barycentric(t,pts):
    a,b,c=t
    basis=np.array([b-a,c-a]).T
    if abs(np.linalg.det(basis))<1e-12:
        return np.empty((0,3))
    u=(pts-a)@np.linalg.inv(basis).T
    return np.c_[1-u.sum(1),u]


def samples_from_intersections(xz,tiles,roof,sky=None):
    projected=roof[:,:,[0,2]]
    # Triangles from the opposite underlay are ignored where a higher face is
    # visible. Keep endpoints of the exact intersected projected polygons.
    overlap=[]
    for q,label in tiles:
        for idx in ([0,1,2],[0,2,3]):
            inds=np.array(q)[idx]
            p=xz[inds]
            limits0,limits1=p.min(0),p.max(0)
            keep=(projected.max(1)>=limits0).all(1)&(projected.min(1)<=limits1).all(1)
            local=roof[keep]
            points=[]
            poly=Polygon(p)
            for t in local:
                tri=Polygon(t[:,[0,2]])
                intersection=poly.intersection(tri)
                if intersection.area>1e-11:
                    points.extend(intersection.exterior.coords[:-1])
            if not points:
                raise ValueError((p,label))
            pts=np.unique(np.round(np.array(points),8),axis=0)
            dense=np.array([(i/12,j/12,(12-i-j)/12) for i in range(13) for j in range(13-i)])
            pts=np.unique(np.r_[pts,np.round(dense@p,8)],axis=0)
            coeff=barycentric(p,pts)
            heights=v4.roof_heights(local,np.c_[pts[:,0],np.zeros(len(pts)),pts[:,1]])
            good=np.isfinite(heights)&(coeff.min(1)>=-1e-6)
            if sky is not None:
                over=v4.roof_heights(sky,np.c_[pts[:,0],np.zeros(len(pts)),pts[:,1]])
                good &= over < heights+.45
            overlap.append((inds,coeff[good],heights[good],pts[good]))
    return overlap


def fit_deck(xz,tiles,supports,clearance=.0015,sky=None,fixed=None,straight_at=None):
    observations=[]
    for label,roof in supports.items():
        target=[(q,kind) for q,kind in tiles if kind==label]
        if not target: continue
        observations.extend(samples_from_intersections(xz,target,roof,sky))
    n=len(xz)
    row=[]
    col=[]
    values=[]
    h=[]
    for indices,coefs,ys,_ in observations:
        k=len(h)
        for ind,c in zip(indices,coefs.T):
            row.extend(range(k,k+len(ys)))
            col.extend([ind]*len(ys))
            values.extend(c)
        h.extend(ys)
    h=np.array(h)
    fit=coo_matrix((values,(row,col)),shape=(len(h),n)).tocsr()
    no_delta=csr_matrix((len(h),1))
    from scipy.sparse import hstack
    constraints=vstack([hstack([-fit,no_delta]),hstack([fit,-np.ones((len(h),1))])])
    bound=np.r_[-h-clearance,h-clearance]
    fixed={} if fixed is None else fixed
    limits=[(fixed[i],fixed[i]) if i in fixed else (None,None) for i in range(n)]+[(.008,None)]
    common={}
    if straight_at is not None:
        at=np.flatnonzero(xz[:,1]==straight_at)
        ends=[at[np.argmin(xz[at,0])],at[np.argmax(xz[at,0])]]
        middle=[j for j in at if j not in ends]
        tied=np.zeros((len(middle),n+1))
        for row,j in zip(tied,middle):
            f=(xz[j,0]-xz[ends[0],0])/(xz[ends[1],0]-xz[ends[0],0])
            row[j]=1.
            row[ends]=[-(1-f),-f]
        common={'A_eq':tied,'b_eq':np.zeros(len(middle))}
    sol=linprog(np.r_[np.zeros(n),1.],A_ub=constraints,b_ub=bound,bounds=limits,method='highs',**common)
    if not sol.success:
        raise ValueError(sol.message)
    # Favor full contact with the substrate once the required thickness is known.
    limits[-1]=(float(sol.x[-1])+1e-7,float(sol.x[-1])+1e-7)
    weights=np.asarray(fit.sum(0)).ravel()
    lower=linprog(np.r_[weights,0.],A_ub=constraints,b_ub=bound,bounds=limits,method='highs',**common)
    y=sol.x[:-1] if not lower.success else lower.x[:-1]
    lifting=fit@y-h
    print('Fit thickness and relief',round(sol.x[-1],6),[float(lifting.min()),float(lifting.max())],len(h))
    return y,float(sol.x[-1])+1e-6


def boards(xz,tiles,y,thickness):
    result=[]
    for inds,label in tiles:
        q=np.c_[xz[inds,0],y[inds],xz[inds,1]]
        low=q-[0,thickness,0]
        # Deck Span gives the original right-forward to left-aft diagonal.
        v=np.array([q[2],q[3],low[2],low[3],q[1],q[0],low[1],low[0]])
        result.append((v,label,thickness))
    return result


def zone_setup(roof,zs,margin,columns=4):
    widths=[float(max(abs(clean_profile(roof,z)[:,0]))) for z in zs]
    widths=[w-min(margin,.2*w) for w in widths]
    profiles=[np.linspace(-1,1,columns+1)]*len(zs)
    return [zs,widths,profiles]


def make_decks(shell,caps):
    top=deck_triangles(shell)
    roof=top[(top[:,:,1].min(1)>=7.77)&(top[:,:,2].max(1)>=-60.0001)]
    # Use the structural crown's longitudinal joints and actual camber breaks.
    axes=main_axes(caps,roof)
    zs,w,split=map(np.array,zip(*axes))
    grid=[[-1,-k/r,0,k/r,1] if k>.003 else [-1,-.5,0,.5,1] for k,r in zip(split,w)]
    print('Main layout',len(zs),np.round(zs,4).tolist())
    nose=-3
    setup={'Main deck':[[zs[:nose+1],w[:nose+1],grid[:nose+1],'Main deck'],
                        [zs[nose:],w[nose:],[[-1,1]]*3,'Main deck']]}
    quarter=roof_zone(top,4.94,5.6+0.30)
    after=roof_zone(top,7.77,8.30)
    setup['Quarterdeck']=[[*zone_setup(quarter,[-101.13,-95.66,-90.21,-84.97,-79.58,-73.70,-67.55],.24),'Quarterdeck']]
    setup['Aft shoulder']=[[*zone_setup(after,[-76.48,-73.78,-71.50,-67.95,-66.69741,-61.,-60.0],.24),'Aft shoulder']]
    setup['Aft shoulder'][0][1][-1]=w[0]
    setup['Aft shoulder'][0][2][-1]=grid[0]
    # The two aft terraces have planar tops and follow the existing tapered plan.
    params=[
        ([-76.34,-68.064],[2.86848,2.86848],'Lower platform',9.78745),
        ([-71.78,-70.81,-68.064],[2.23,2.86848,2.86848],'Upper platform',10.98745),
    ]
    panels=[]
    seam=None
    for key,s,base in [('Main deck',setup['Main deck'],roof),('Aft shoulder',setup['Aft shoulder'],after),
                       ('Quarterdeck',setup['Quarterdeck'],quarter)]:
        xz,tiles=deck_grid(s)
        print(key)
        fixed={j:yy for j,yy in zip(np.flatnonzero(xz[:,1]==-60.),seam)} if key=='Aft shoulder' else None
        y,thick=fit_deck(xz,tiles,{key:base},sky=top if key=='Quarterdeck' else None,
                         clearance=.0022 if key=='Quarterdeck' else .0015,fixed=fixed,
                         straight_at=zs[nose] if key=='Main deck' else None)
        if key=='Main deck':
            seam=y[xz[:,1]==-60.]
        panels.extend(boards(xz,tiles,y,thick))
    for zs,ws,key,y in params:
        xz,tiles=deck_grid([[zs,ws,[[-1,1]]*len(zs),key]])
        panels.extend(boards(xz,tiles,np.full(len(xz),y+.002),.008))
    return panels


def build():
    p,v,c=load(INPUT)
    old={int(part.get('instanceId')):g for part,g in zip(p,v)}
    side,crown,skin,cap=rebuilt_bow(old)
    ids=[int(q.get('instanceId')) for q in p]
    shell=np.array([old[i] for i,q in zip(ids,p) if i not in NEW_CHINE|NEW_CROWN and q.find('color').get('deckType')!='Wooden']+side+crown)
    caps=[old[i] for i in ids if 1084<=i<=1135 or (2330<=i<=2445 and i not in NEW_CROWN and
            old[i][:,1].min()>=7.24999 and old[i][:,1].max()>7.5)]+crown
    print('Crown parts',len(caps))
    decks=make_decks(shell,caps)
    records=[(q,'Bow side',0) for q in side]+[(q,'Bow crown',0) for q in crown]+decks
    build_map={}
    root=ET.parse(INPUT)
    ship=root.find('ship')
    groups=ship.find('partGroups')
    deleted=NEW_CHINE|NEW_CROWN|{i for i,q in zip(ids,p) if q.find('color').get('deckType')=='Wooden'}
    marked={i for i,d in zip(ids,c) if d=='FF0000'}
    assert marked<=deleted
    for q in list(ship.findall('part')):
        if int(q.get('instanceId')) in deleted:
            ship.remove(q)
    added={'Topsides':[],'Deck':[]}
    next_id=max(ids)+1
    for vertices,label,thickness in records:
        if native.volume(vertices,F)<=0 or normals(vertices[F[:2]]).sum(0)[2]<=0:
            raise ValueError((label,vertices.tolist()))
        piece=serialize(next_id,vertices,WOOD if thickness else PAINT)
        if thickness:
            piece.find('color').set('deckType','Wooden')
        ship.insert(len(ship)-1,piece)
        added['Deck' if thickness else 'Topsides'].append(next_id)
        build_map[next_id]=(label,vertices,thickness)
        next_id+=1
    for g in groups:
        name=g.get('name')
        through=[int(i) for i in g.get('ids').split(',') if i and int(i) not in deleted]
        through+=added.get(name,[])
        if int(g.get('primary')) not in through:
            g.set('primary',str(through[0]))
        g.set('ids',','.join(map(str,through)))
    ship.set('description','GW96 | Simplified bow stem, flush thin trapezoid deck')
    ET.indent(root)
    root.write(OUTPUT,encoding='utf-8',xml_declaration=True)
    print('Saved',len(ship.findall('part')),Counter(r[1] for r in records),len(deleted), flush=True)
    return build_map,deleted,marked,skin,cap


if __name__=='__main__':
    build()
