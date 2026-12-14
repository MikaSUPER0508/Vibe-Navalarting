
from survey_v20 import *
from copy import deepcopy
import json
from validate_v8 import exterior

B, N, S = A.B, A.N, A.R
MIRROR = np.array([-1., 1., 1.])
MODEL = D/'Grozovoi_V20.na'
LOW, TOP, DARK_TOP = .125, .252, .319
PAINT = ('554839','A2A29E','171D24')
DECK = S.DECK
MIN_AREA = 8.e-8
HULLS = ('Hull Midbody','Bow Hull','Stern Hull')

def faces(poly):
    if len(poly)<3:
        return []
    poly = np.array(poly)
    poly = poly[np.linalg.norm(poly-np.roll(poly,1,axis=0),axis=1)>1.e-7]
    if len(poly)<3 or A.H.area(poly)<MIN_AREA:
        return []
    return [poly] if len(poly)<=4 else A.triangulate(poly)

def clip(poly, planes):
    for axis,y,sg in planes:
        poly=B.clip(poly,axis,y,sg)
        if len(poly)<3:
            break
    return poly

def style(target,source,color):
    for k,val in source.attrib.items():
        if k not in ('id','instanceId'):
            target.set(k,val)
    for tag in ('color','armor'):
        dest=target.find(tag)
        dest.attrib.update(source.find(tag).attrib)
    target.find('color').set('hex',color)

def shape(s,v,g,i,reason,color=None):
    old=s.parts[i]
    i=s.solid(v,g,reason,instance=i)
    if color:
        s.parts[i].find('color').set('hex',color)
    return i

def plate(s,q,back,g,col,reason,source=None):
    if A.H.area(q)<MIN_AREA:
        return []
    for ptr in (q,back):
        for a,b in zip(ptr,np.roll(ptr,1,axis=0)):
            if np.linalg.norm(a-b)<1e-8:
                return []
    for sh in (0,1,2,3):
        if sh>=len(q):
            break
        try:
            i=A.plate(s,np.roll(q,sh,axis=0),np.roll(back,sh,axis=0),g,reason,col)
            if source is not None:
                style(s.parts[i],source,col)
            return [i]
        except ValueError:
            continue
    if len(q)==4:
        return sum((plate(s,q[k],back[k],g,col,reason,source)
                    for k in ([0,1,2],[2,3,0])),[])
    raise ValueError(('Could not reconstruct face',g,q,back))

def split_axis(v, axis, lo,hi):
    use_lo=lo>v[:,axis].min()+2e-6
    use_hi=hi<v[:,axis].max()-2e-6
    for bit in (1,2,4):
        a,b=R.band(v,bit)
        if v[a,axis].mean()>v[b,axis].mean():
            a,b=b,a
        if np.max(v[a,axis])>min(hi,lo if use_lo else hi)+2e-6:
            continue
        if np.min(v[b,axis])<max(lo,hi if use_hi else lo)-2e-6:
            continue
        out=v.copy()
        d=v[b]-v[a]
        for dst,level,use in ((a,lo,use_lo),(b,hi,use_hi)):
            if not use:
                continue
            k=np.divide(level-v[a,axis],d[:,axis],out=np.zeros(len(d)),where=abs(d[:,axis])>1e-8)
            out[dst]=v[a]+d*np.clip(k,0,1)[:,None]
        return out
    return None

def wide(v):
    return np.min(v[:,0])<-.006 and np.max(v[:,0])>.006

def outer_faces(v,f):
    _,bit,a,b=R.thickness_axis(v)
    c=v.mean(0)
    if abs(c[0])>.014:
        outer=a if v[a,0].mean()*np.sign(c[0])>v[b,0].mean()*np.sign(c[0]) else b
        inner=outer^bit
    else:
        outer=a if v[a,2].mean()>v[b,2].mean() else b
        if abs(v[a,2].mean()-v[b,2].mean())<.001:
            outer=a if v[a,1].mean()<v[b,1].mean() else b
        inner=outer^bit
    ids=[tri for tri in f if set(tri)<=set(outer)]
    return np.array(ids),bit,(v[inner]-v[outer]).mean(0)

def clip_existing(s,i,bands,reason,exact=False):
    old=s.parts[i]
    g=R.member(s,i)
    v,f=R.geom(old)
    produced=[]
    if old.get('id')!='701':
        raise ValueError(('Expected vertex hull',i))
    for a,b,c in bands:
        lo,hi=max(a,v[:,1].min()),min(b,v[:,1].max())
        if hi-lo<3e-6:
            continue
        col=c or old.find('color').get('hex')
        q=None if exact else split_axis(v,1,lo,hi)
        if q is not None:
            try:
                key=s.solid(q,g,reason,col)
                style(s.parts[key],old,col)
                produced.append(key)
                continue
            except ValueError:
                pass
        if wide(v) and R.thickness_axis(v)[0]>.05:
            normal=B.unit(B.normal(v[f]))
            symmetric=np.linalg.norm(v[:,None]-v[None]*MIRROR,axis=2).min(1).max()<.0005
            side=f[(normal[:,0]>.08) if symmetric else (np.abs(normal[:,0])>.08)]
            for idx in side:
                p=clip(v[idx],[(1,lo,1),(1,hi,-1)])
                for qq in faces(p):
                    if np.any(qq[:,0]>.004) and np.any(qq[:,0]<-.004):
                        # A slanted stern/bow centerline face needs its own normal.
                        n=B.unit(B.normal(v[idx]))
                        bb=qq-n*.014
                    elif symmetric:
                        bb=qq*MIRROR
                    else:
                        bb=qq.copy()
                        bb[:,0]=0.
                    produced.extend(plate(s,qq,bb,g,col,reason,old))
            continue
        indices,bit,depth=outer_faces(v,f)
        for ids in indices:
            q0=v[ids]
            for q in faces(clip(q0,[(1,lo,1),(1,hi,-1)])):
                if np.ptp(q[:,1])<.000025 and min(q[:,1])-lo<.000001:
                    continue
                # Slice the exterior exactly, then interpolate the opposite
                # face so both sides of a paint joint share the same geometry.
                e=(q0[1:]-q0[0]).T
                xy=np.linalg.lstsq(e,(q-q0[0]).T,rcond=None)[0].T
                w=np.c_[1-xy.sum(1),xy]
                back=w@v[ids^bit]
                back[:,1]=q[:,1]
                if np.linalg.norm(q-back,axis=1).min()<1e-5:
                    back=q+depth
                    back[:,1]=q[:,1]
                try:
                    produced.extend(plate(s,q,back,g,col,reason,old))
                except ValueError:
                    back=q+depth
                    back[:,1]=q[:,1]
                    if np.linalg.norm(B.normal(q[:3]))<1e-6:
                        continue
                    produced.extend(plate(s,q,back,g,col,reason,old))
    if not produced and any(min(b,v[:,1].max())-max(a,v[:,1].min())>4e-6 for a,b,_ in bands):
        raise ValueError(('Clipping lost all surviving side geometry',i))
    s.remove(i,reason)
    return produced

def body(s):
    g='Bow Hull'
    z0=53.
    y0=LOW
    existing=[(i,*R.geom(s.parts[i])) for i in list(s.groups[g])]
    t=np.concatenate([v[f] for _,v,f in existing])
    ts=np.concatenate([v[f] for i,v,f in existing if v[:,2].min()<53.001 and v[:,2].max()>53.002])
    right=A.T[(A.T[:,:,2].max(1)>z0)&(A.T[:,:,1].min(1)<y0)&(A.T[:,:,0].min(1)>=-1.e-7)]
    right=right[np.abs(B.normal(right)[:,0])>1.e-9]
    center=right.mean(1)
    envelope=exterior(center[:,1:],right,1)
    right=right[abs(envelope-center[:,0])<.0002]
    coloured=[]
    for i,v,f in existing:
        if v[:,2].max()<z0+.0001 or v[:,1].min()>=y0-.000001:
            continue
        if v[:,2].min()<z0-.00001:
            raise ValueError(('Forward cut crosses an unchanged frame',i))
        if v[:,1].max()<=y0+1e-6:
            s.remove(i,'Replace the underwater bow with closed, symmetrical OBJ loft cells')
        else:
            coloured.extend(clip_existing(s,i,[(y0,TOP,PAINT[1]),(TOP,DARK_TOP,PAINT[2]),
                     (DARK_TOP,np.inf,None)],'Trim and colour the upper bow at the shared paint cuts',exact=True))
    seam=A.section_lines(ts,2,z0+.000002)
    ys=np.unique(np.r_[-4.38, y0,seam[:,:,1].ravel().round(6)])
    ys=ys[(ys>-4.379999)&(ys<y0-.000001)]
    oldcap=exterior(np.c_[ys,np.full(len(ys),z0+.000002)],ts,1)
    keep=np.isfinite(oldcap)
    ys=ys[keep]
    top=A.section_lines(t,1,y0).reshape(-1,3)
    top=top[(top[:,0]>0)&(top[:,2]>z0+1e-7)]
    upper=exterior(top[:,1:],t,1)
    stations=np.unique(top[abs(upper-top[:,0])<1e-5,2].round(7))
    # Tessellate the true outer flank at the original frame stations and at
    # the few height breaks on the installed Z=53 bulkhead.
    from meshops import compact, pair_faces
    patches=[]
    for tri in right:
        # Using the existing joint breaks where they touch the cut ensures
        # a literal identical polyline on the unchanged midship bulkhead.
        p=clip(tri,[(2,z0,1),(1,y0,-1)])
        if len(p)<3:
            continue
        near=np.sum(abs(p[:,2]-z0)<1e-6)
        slabs=[p]
        if near>=2:
            cuts=[p[:,1].min(),*ys[(ys>p[:,1].min()+1e-6)&(ys<p[:,1].max()-1e-6)],p[:,1].max()]
            slabs=[clip(p,[(1,a,1),(1,b,-1)]) for a,b in zip(cuts,cuts[1:])]
        if np.sum(abs(p[:,1]-y0)<1e-6)>=2:
            breaks=[p[:,2].min(),*stations[(stations>p[:,2].min()+1e-5)&(stations<p[:,2].max()-1e-5)],p[:,2].max()]
            slabs=[clip(r,[(2,a,1),(2,b,-1)]) for r in slabs for a,b in zip(breaks,breaks[1:])]
        for q in slabs:
            for p1 in faces(q):
                patches.extend(A.triangulate(p1))
    pts=np.unique(np.concatenate(patches).round(7),axis=0)
    keys={tuple(v):i for i,v in enumerate(pts)}
    ff=np.array([[keys[tuple(v.round(7))] for v in m] for m in patches])
    xref=exterior(np.c_[pts[:,1],np.full(len(pts),z0+.000002)],A.T,1)
    xold=exterior(np.c_[pts[:,1],np.full(len(pts),z0+.000002)],ts,1)
    diff=np.where(np.isfinite(xold)&np.isfinite(xref),xold-xref,0.)
    weight=np.maximum(0.,1.-(pts[:,2]-z0)/2.47)**2
    pts[:,0]+=weight*diff
    # At the shared horizontal cut, use the actual retained upper hull.
    edge=(abs(pts[:,1]-y0)<1.e-6)
    ew=exterior(pts[edge,1:],t,1)
    pts[edge,0]=np.where(np.isfinite(ew),ew,pts[edge,0])
    # A closed wedge is valid at the stem. A tiny centerline landing keeps
    # its native quadrilateral end from collapsing in the editor.
    pts[:,0]=np.maximum(pts[:,0],.000020)
    ls=np.array([g]*len(ff))
    cells=[]
    units=pair_faces(pts,ff,ls)
    # Merge only planar neighbours; use the original diagonal wherever they bend.
    for idx,_,src in units:
        p=pts[idx]
        if np.max(abs(p[:,0]))<.0005:
            continue
        if len(idx)==4:
            flattened=abs(np.dot(p[3]-p[0],B.unit(B.normal(p[:3]))))
            if flattened>.00022:
                for k in src:
                    q=pts[ff[k]]
                    if np.max(abs(q[:,0]))>=.0005:
                        cells.extend(plate(s,q,q*MIRROR,g,PAINT[0],'Closed underwater bow between both OBJ flanks'))
                continue
            p=p[[0,1,3,2]]
        cells.extend(plate(s,p,p*MIRROR,g,PAINT[0],'Closed underwater bow between both OBJ flanks'))
    if len(cells)<20:
        raise ValueError(('Missing transverse bow cells',len(cells)))
    return dict(ids=cells,already_coloured=coloured,entry_z=z0,exit_y=y0,entry_stations=ys.tolist())

# Stations on the source's deck margin. The four heights are the retained
# weather deck edge and the exterior endpoints of the lower plating.
BOW_RIM = [
    # station, inboard X, deck Y, outboard X, hull joint Y
    (53.,4.561575,5.01572,4.671575,4.898563),
    (55.47,4.177184,5.089899,4.217184,4.99264),
    (58.4985,3.486,5.322,3.5055,5.214),
    (60.9525,2.85,5.5005,2.868,5.3925),
    (63.18,2.1945,5.6565,2.214,5.547),
    (65.001,1.5705,5.793,1.59,5.664),
    (66.2205,1.0965,5.895,1.116,5.7375),
    (67.215,.651,5.9865,.6705,5.7975),
    (68.2905,.1065,6.0765,.12904138,5.86722207),
    (68.3025,.09378358,6.07739552,.123,5.868),
    (68.3535,.03973881,6.08120149,.075,5.871),
    (68.39096,.00004239,6.08399701,.00008,5.8754952),
]
RIM_DECK={11194,11195,11202,11203,11220,11221,11244,11245,11260,11261,
          11264,11265,11352,11353,11472,11473,11474,11476,11477,11478,11480,11481,11482}
RIM_SIDE=set(range(11134,11163))-{11136}
RIM_SIDE.update((11296,11297,11507,11508,11509,11510))
def roof(s):
    for i in RIM_DECK|RIM_SIDE|{8704,8706}:
        if i in s.parts:
            s.remove(i,'Remove the stacked raised lip and its redundant liner')
    result=[]
    for i in s.groups['Deck']:
        v,_=R.geom(s.parts[i])
        if v[:,2].min()>=53-.000005 and s.parts[i].find('color').get('hex')=='E2E2E2':
            s.parts[i].find('color').set('hex',DECK)
            s.changed[i]='Restore the common foredeck finish used beneath the white inspection paint'
    for j,(a,b) in enumerate(zip(BOW_RIM,BOW_RIM[1:])):
        def station(row):
            z,x,y,xx,yy=row
            yl=y
            if j==0 and z==53.:
                yl=5.013563
            # The skin and deck now share this one closed part. Use the
            # real sloped underside when the plank meets the top of the hull.
            floor=y-.024 if z>55.47001 else (4.981899 if z>53.001 else 4.898563)
            return np.array([[x,y,z],[xx,yl,z],[x,floor,z],[xx,yy,z]])
        a,b=station(a),station(b)
        for sign in (1,-1):
            v=np.r_[b,a]*[sign,1,1]
            result.append(s.solid(v,'Deck',
                'Single flush deck-to-side join replaces cap, inner liner and outer lip',DECK))
    # Single total closure at the near-zero breadth tip. This is the existing
    # source tip, shared at X=0 rather than two intersecting plate backs.
    z,x,y,xx,yy=BOW_RIM[-1]
    a=np.array([[xx,y,z],[-xx,y,z],[xx,yy,z],[-xx,yy,z]])
    b=np.array([[.000010,6.084,68.391],[-.000010,6.084,68.391],
                [.000010,5.8755,68.391],[-.000010,5.8755,68.391]])
    try:
        result.append(s.solid(np.r_[b,a],'Deck','Close the apex on the centerline',DECK))
    except ValueError:
        pass
    return result

def stern(s):
    edge=np.array([[5.8155,3.5385,-58.4985],[5.541,3.558,-64.9995]])
    # Rebuild both green quarter faces from the same three source vertices.
    # Their upper edge is also the edge of the weather deck, and the inner
    # diagonal sits wholly within the quarter.
    q=np.array([edge[1],[5.1795,2.6175,-66.0015],[5.4885,3.5625,-66.3525]])
    green=[]
    for i,sign in ((11820,1.),(11824,-1.)):
        p=s.parts[i]
        a=q*[sign,1,1]
        back=a+[-sign*.017,-.013,0.]
        green.extend(plate(s,a,back,'Stern Hull',S.HULL,'Rebuild the green quarter with a directly seated mirror pair',p))
        s.remove(i,'Replace the old green quarter plating')
    # Lower the hidden backing and seat the shoulder on the actual deck edge.
    moved=[]
    for i in (11570,11569,11636,11635,12117,12118,12119,12120,12126,12125):
        if i not in s.parts or R.member(s,i)!='Stern Hull':
            continue
        v,_=R.geom(s.parts[i])
        if v[:,1].max()<3.46:
            continue
        rec=R.altered_rim_backing(s,i,.013)
        if rec['move_m']:
            moved.append(rec)
        if i in (12117,12118,12119,12120):
            v,_=R.geom(s.parts[i])
            a=v.copy()
            span=edge[0,2]-edge[1,2]
            for j,point in enumerate(v):
                f=(point[2]-edge[1,2])/span
                if not -.000001<=f<=1.000001:
                    continue
                expected=edge[1]+f*(edge[0]-edge[1])
                if abs(abs(point[0])-expected[0])<.0006 and abs(point[1]-expected[1])<.003:
                    a[j,1]=expected[1]
            if not np.array_equal(a,v):
                shape(s,a,'Stern Hull',i,'Snap the upper quarter skin to the weather deck edge')
    # The two very narrow far-aft deck runners sit on the true OBJ edge,
    # end against the adjacent weather deck, and no longer float on the skin.
    for i in (11542,11543,11709,11710):
        v,f=R.geom(s.parts[i])
        v=v.copy()
        top=np.argsort(v[:,1])[-4:]
        for k in range(8):
            if k not in top:
                v[k,1]-=.007
        shape(s,v,'Deck',i,'Seat the quarter deck margin into the side hull',DECK)
    return dict(green_ids=green,backings=moved,deck_edge=edge.tolist(),green_outer=q.tolist())

def waterline(s, already_coloured):
    result={}
    for g in HULLS:
        changes=[]
        for i in list(s.groups[g]):
            if i in already_coloured:
                continue
            p=s.parts[i]
            v,f=R.geom(p)
            if p.get('id')!='701':
                continue
            low,high=v[:,1].min(),v[:,1].max()
            cs=p.find('color')
            if high<=LOW+2e-6:
                cs.set('hex',PAINT[0])
                if i not in s.added:
                    s.changed[i]='Apply underwater colour sampled from the original texture'
                continue
            if low>=DARK_TOP-2e-6:
                continue
            intervals=[(-np.inf,LOW,PAINT[0]),(LOW,TOP,PAINT[1]),
                        (TOP,DARK_TOP,PAINT[2]),(DARK_TOP,np.inf,None)]
            intervals=[(a,b,c) for a,b,c in intervals if min(b,high)-max(a,low)>3e-6]
            if len(intervals)==1:
                a,b,c=intervals[0]
                if c:
                    cs.set('hex',c)
                continue
            changes.extend(clip_existing(s,i,intervals,'Separate the texture waterline at three shared hull joints',
                                         exact=g=='Bow Hull'))
        result[g]=changes
    for g in ('Hull Fittings','Shafts and Rudder'):
        for i in s.groups[g]:
            p=s.parts[i]
            v,_=R.geom(p)
            c=p.find('color')
            if v[:,1].max()<LOW and c.get('hex')==S.HULL:
                c.set('hex',PAINT[0])
                s.changed[i]='Continue the underwater finish on fully submerged hull fittings'
    return result

def main():
    S.INPUT=P
    S.OUT=D
    S.MODEL=MODEL
    s=S.Ship()
    for col,ids in marks.items():
        for i in ids:
            s.parts[i].find('color').set('hex',old[i].find('color').get('hex'))
            s.changed[i]='Restore paint after repairing the marked geometry'
    d={}
    d['deck']=roof(s)
    print('roof',len(d['deck']),flush=True)
    d['bow']=body(s)
    print('bow',len(d['bow']['ids']),flush=True)
    d['stern']=stern(s)
    print('stern',len(d['stern']['green_ids']),len(d['stern']['backings']),flush=True)
    d['waterline']=waterline(s,set(d['bow']['already_coloured']+d['bow']['ids']))
    print('waterline',[(g,len(v)) for g,v in d['waterline'].items()],flush=True)
    s.finish()
    s.ship.set('description','Grozovoi V20 | flush foredeck, closed bow sections, textured waterline and stern quarter')
    A.ET.ElementTree(s.root).write(MODEL,encoding='utf-8',xml_declaration=True)
    d.update(input=A.digest(P),output=A.digest(MODEL),removed=s.removed,added=s.added,changed=s.changed)
    (D/'Build.json').write_text(json.dumps(d,indent=2),encoding='utf-8')
    print('model',len(s.parts),A.digest(MODEL))

if __name__=='__main__':
    main()

