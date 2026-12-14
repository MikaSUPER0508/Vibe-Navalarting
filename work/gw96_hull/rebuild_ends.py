from collections import Counter, defaultdict
from copy import deepcopy
import json
import xml.etree.ElementTree as ET

import orthogonal as O
from orthogonal import F, PAINT, SourceHull, native, normals, np, serialize, sha
from orth_probe import load


BASE = O.MODEL
OUT = O.D.parents[1]/'outputs/GW96_Hull_Ends_Rebuilt'
BASE_MAP = O.OUT/'station_build.json'
if (O.D/'input/GW96_Hull_Stationed.na').is_file():
    BASE = O.D/'input/GW96_Hull_Stationed.na'
    BASE_MAP = O.D/'input/station_build.json'
    OUT = O.D/'output'
MODEL = OUT/'GW96_Hull_Ends_Rebuilt.na'
AFTER = -100.
FORE = 100.362137
QUARTER_JOIN = -67.947
STEP_BACK = -77.29339
STEP_FORWARD = -67.947
STEP_WIDTH = 2.98848
STEP_FLOOR = 5.45
KEEL_JOIN = -70.
KEEL_AFT = -90.226425
KEEL_TOP = -2.70
SWAP = np.array([1,0,3,2,5,4,7,6])


def horizontal(source,y):
    return O.cut(source.tris[:,:,[0,2,1]],y+2e-7)


def at_x(segments,x,side):
    a,b=segments.transpose(1,0,2)
    dx=b[:,0]-a[:,0]
    use = (abs(dx)>1e-10)&(np.minimum(a[:,0],b[:,0])-1e-6<=x)&(x<=np.maximum(a[:,0],b[:,0])+1e-6)
    if not use.any():
        return None
    t=np.clip((x-a[use,0])/dx[use],0,1)
    z=a[use,1]+t*(b[use,1]-a[use,1])
    return max(z) if side>0 else min(z)


def join_ring(worlds,z):
    v=[]
    for p in worlds:
        if p[0,2]<z-1e-6 or p[-1,2]>z+1e-6:
            continue
        out=p[4:]+(p[:4]-p[4:])*(z-p[4,2])/(p[0,2]-p[4,2])
        v.extend(out)
    points=np.array(v)
    return points[points[:,0]>=-1e-6]


def width_of(ring,y):
    yy=np.unique(ring[:,1].round(6))
    w=[np.max(ring[np.isclose(ring[:,1],h,atol=1e-6),0]) for h in yy]
    return np.interp(y,yy,w)


def layer_color(y):
    if y < -1e-6:
        return 'Underwater hull'
    if y < .75-1e-6:
        return 'Black waterline band'
    return 'Topsides'


def emit(parts,front,back,group,zone):
    p=np.r_[front,back]
    vol=native.volume(p,F)
    if vol<=1e-8:
        return
    if normals(p[F[:2]]).sum(0)[2]<=1e-9:
        raise ValueError(('ABCD cannot face forward',p.round(6).tolist()))
    parts.append((p,group,zone))


def symmetric_part(parts,front,back,group,zone):
    emit(parts,front,back,group,zone)
    p=np.r_[front,back][SWAP]*[-1,1,1]
    emit(parts,p[:4],p[4:],group,zone)


def crop(p,a,b):
    z0,z1=p[[4,0],2]
    if min(b,z1)-max(a,z0)<3e-5:
        return None
    aft=p[4:]+(p[:4]-p[4:])*((max(a,z0)-z0)/(z1-z0)) if z0<a else p[4:]
    fore=p[4:]+(p[:4]-p[4:])*((min(b,z1)-z0)/(z1-z0)) if z1>b else p[:4]
    return np.r_[fore,aft]


def clip_inner(worlds,rows):
    kept=[]
    for p,r in zip(worlds,rows):
        if p[0,2]<=AFTER+1e-5 or p[4,2]>=FORE-1e-5:
            continue
        q=p.copy()
        a,b=p[4,2],p[0,2]
        cuts=[]
        if a<AFTER:
            q[4:]=p[4:]+(p[:4]-p[4:])*((AFTER-a)/(b-a))
            cuts.append(AFTER)
        if b>FORE:
            q[:4]=p[4:]+(p[:4]-p[4:])*((FORE-a)/(b-a))
            cuts.append(FORE)
        kept.append((q,r,cuts))
    return kept


def crown(source,z,ybase,width):
    seg,_,_=source.section(z)
    a,b=seg.transpose(1,0,2)
    is_deck=(seg[:,:,1].min(1)>4.81)&(seg[:,:,1].max(1)<5.91)&(abs(b[:,0]-a[:,0])>2.4*abs(b[:,1]-a[:,1]))
    if not np.any(is_deck):
        raise ValueError(('Missing quarterdeck',z))
    deck=seg[is_deck]
    edge=deck.reshape(-1,2)
    rim=edge[abs(edge[:,0]).argmax()]
    rim=np.array([abs(rim[0]),rim[1]])
    a,b=deck.transpose(1,0,2)
    def height(x):
        u=((a[:,0]<=x)&(b[:,0]>=x)) | ((b[:,0]<=x)&(a[:,0]>=x))
        u &= abs(b[:,0]-a[:,0])>1e-10
        if not u.any():
            return rim[1]
        t=(x-a[u,0])/(b[u,0]-a[u,0])
        return float(max(a[u,1]+t*(b[u,1]-a[u,1])))
    x=[0.,.5*min(width,rim[0]),rim[0]]
    y=[height(0),height(x[1]),float(rim[1])]
    return np.array(x),np.maximum(y,ybase),np.array([0,x[1],width])


def quarterdeck(source,worlds,transom):
    # Y=4.80 is the common horizontal floor for the new cambered quarterdeck.
    base_y=4.80
    cuts=np.r_[AFTER,-96.,-92.,-88.,-84.,-80.,-77.29339,-74.,-70.,QUARTER_JOIN]
    for p in worlds:
        if np.ptp(p[:4,1])<10 and abs(p[0,1]-base_y)<1e-6 and abs(p[4,1]-base_y)<1e-6:
            cuts=np.r_[cuts,p[[4,0],2]]
    cuts=np.unique(cuts[(cuts>=AFTER)&(cuts<=QUARTER_JOIN)].round(6))
    cuts=cuts[np.r_[True,np.diff(cuts)>3e-5]]
    cuts=np.r_[cuts[cuts<QUARTER_JOIN-3e-5],QUARTER_JOIN]
    specs=[]
    for z in cuts:
        ring=join_ring(worlds,float(z))
        w=float(width_of(ring,[base_y])[0])
        specs.append(crown(source,float(z),base_y,w))
    parts=[]
    rim=transom.top_edges[-1]
    t_x=np.array([0,.5*rim[0],rim[0]])
    t_y=np.interp(t_x,transom.top_edges[:,0],transom.top_edges[:,1])
    t_z=np.polyval(transom.fit,t_y)
    sw,sz=transom.rail(base_y)
    bx=np.array([0,t_x[1],sw])
    for strip in range(2):
        k=strip
        def ring(i):
            x,y,base=specs[i]
            z=cuts[i]
            return np.array([[x[k+1],y[k+1],z],[x[k],y[k],z],[base[k+1],base_y,z],[base[k],base_y,z]])
        ext=np.array([[t_x[k+1],t_y[k+1],t_z[k+1]],[t_x[k],t_y[k],t_z[k]],
                      [bx[k+1],base_y,sz],[bx[k],base_y,sz]])
        symmetric_part(parts,ring(0),ext,'Topsides','Quarterdeck crown')
        for i in range(len(cuts)-1):
            symmetric_part(parts,ring(i+1),ring(i),'Topsides','Quarterdeck crown')
    return parts


def ordinate(segments,x,highest=False):
    a,b=segments.transpose(1,0,2)
    d=b[:,0]-a[:,0]
    eligible=(abs(d)>1e-10)&(np.minimum(a[:,0],b[:,0])-1e-7<=x)&(x<=np.maximum(a[:,0],b[:,0])+1e-7)
    if not eligible.any():
        return None
    k=np.clip((x-a[eligible,0])/d[eligible],0,1)
    y=a[eligible,1]+k*(b[eligible,1]-a[eligible,1])
    return float(y.max() if highest else y.min())


def submerged_keel(source,worlds):
    cuts=np.array([KEEL_AFT,-90.113213,-90.,-89.69517,-88.12,-87.53283,-85.237526,-85.047691,-84.,
                   -82.53283,-81.3,-80.182518,-80.,-77.5,-75.,-72.5,KEEL_JOIN])
    top=worlds[(np.abs(worlds[:,[2,6],1]-KEEL_TOP)<1e-6).all(1)]
    kids=top[:,[0,4],2].ravel()
    for z in np.unique(kids[(kids>KEEL_AFT)&(kids<KEEL_JOIN)]):
        i=int(np.argmin(abs(cuts-z)))
        if abs(cuts[i]-z)<.00004:
            cuts[i]=z
        else:
            cuts=np.r_[cuts,z]
    cuts.sort()
    # The original skeg has a narrow, nearly vertical face. Build it as its
    # own solid under the fair hull, with the same vertical formers as the bilge.
    skeg_keys=np.array([[KEEL_AFT,.0004],[-90.113213,.15],[-90.,.30],[-89.69517,.274067],[-85.047691,.233334],
                         [-82.53283,.2542],[-80.,.30],[-75.,.30],[KEEL_JOIN,.30]])
    shapes=[]
    for z in cuts:
        source_cut,y0,_=source.section(float(z))
        base_ring=join_ring(worlds,z)
        width=float(width_of(base_ring,[KEEL_TOP])[0])
        limit=min(width*.85,float(np.interp(z,skeg_keys[:,0],skeg_keys[:,1])))
        x=np.r_[0.,limit,limit+(width-limit)*np.array([.14,.36,.64,1.])]
        inner_y=ordinate(source_cut,limit*.993)
        outer_y=ordinate(source_cut,min(width*.96,limit+.025))
        ys=np.array([y0]+[ordinate(source_cut,float(a)) or KEEL_TOP for a in x[1:-1]]+[KEEL_TOP])
        ys=np.minimum(ys,KEEL_TOP)
        shapes.append((x,ys,min(KEEL_TOP,inner_y if inner_y is not None else y0),
                       min(KEEL_TOP,outer_y if outer_y is not None else y0)))
    parts=[]
    for k,z in enumerate(cuts[:-1]):
        for col in range(5):
            def frame(i):
                x,y,inner,outer=shapes[i]
                ym,yh=y[col:col+2]
                if col==0:
                    yh=inner
                elif col==1:
                    ym=outer
                return np.array([[x[col+1],KEEL_TOP,cuts[i]],[x[col],KEEL_TOP,cuts[i]],
                                 [x[col+1],yh,cuts[i]],[x[col],ym,cuts[i]]])
            a,b=frame(k),frame(k+1)
            if normals(b[F[:2]]).sum(0)[2]<=1e-9:
                span=b[0,2]-a[0,2]
                b+=(a-b)*(min(.0002,span*.02)/span)
            symmetric_part(parts,b,a,'Underwater hull','Skeg and bilge')
    return parts


def step_deck(worlds):
    parts=[]
    low=5.45
    high=8.25
    top_aft=-76.75426
    back=np.array([[STEP_WIDTH,high,top_aft],[-STEP_WIDTH,high,top_aft],
                   [STEP_WIDTH,4.80,STEP_BACK],[-STEP_WIDTH,4.80,STEP_BACK]])
    front=back.copy()
    front[:,2]=STEP_FORWARD
    emit(parts,front,back,'Topsides','Aft deck step face')
    seam=join_ring(worlds,STEP_FORWARD)
    outline=O.YS[20:29]
    for i,(lo,hi) in enumerate(zip(outline,outline[1:])):
        w=width_of(seam,[hi,lo])
        front=np.array([[w[0],hi,STEP_FORWARD],[STEP_WIDTH,hi,STEP_FORWARD],
                        [w[1],lo,STEP_FORWARD],[STEP_WIDTH,lo,STEP_FORWARD]])
        back=front.copy()
        if i==0:
            front[2:,1]=4.80
            front[2,0]=float(width_of(seam,[4.80])[0])
            back=front.copy()
        z=STEP_BACK+(np.maximum(back[:,1],low)-low)*(top_aft-STEP_BACK)/(high-low)
        back[:,2]=np.minimum(z+1.407*(back[:,0]-STEP_WIDTH),STEP_FORWARD-.00025)
        symmetric_part(parts,front,back,'Topsides','Aft deck step wings')
    return parts


class Stern:
    def __init__(self,source):
        self.source=source
        t=source.tris
        n=normals(t)
        is_transom=(t[:,:,2].max(1)<-101)&(n[:,2]<-.89*np.linalg.norm(n,axis=1))
        self.transom=t[is_transom]
        p=np.unique(self.transom.reshape(-1,3),axis=0)
        self.fit=np.linalg.lstsq(np.c_[p[:,1],np.ones(len(p))],p[:,2],rcond=None)[0]
        self.low=p[:,1].min()
        self.high=p[:,1].max()
        self.top_edges=p[(p[:,0]>=0)&(p[:,1]>5.55)]
        self.top_edges=self.top_edges[np.argsort(self.top_edges[:,0])]

    def rail(self,y):
        if y>=self.low:
            t=O.cut(self.transom[:,:,[0,2,1]],max(y,self.low+2e-7))
            if len(t):
                w=max(abs(t[:,:,0].ravel()))
                return w,float(np.polyval(self.fit,y))
        t=horizontal(self.source,y)
        if not len(t):
            return 0.,AFTER
        z=float(t[:,:,1].min())
        return 0.,min(AFTER,z)

    def build(self,ring):
        parts=[]
        top=4.80
        bottom=ring[:,1].min()
        yy=sorted(set(np.round(ring[(ring[:,1]<=top+1e-5),1],6))|{float(bottom),float(self.low),-.96,-.76,-.45,.40,1.45,2.8,4.2,top})
        yy=[y for i,y in enumerate(yy) if y>=bottom-1e-6 and y<=top+1e-6 and (i==0 or y-yy[i-1]>1e-5)]
        for y0,y1 in zip(yy,yy[1:]):
            x0,x1=width_of(ring,[y0,y1])
            a0,z0=self.rail(y0)
            a1,z1=self.rail(y1)
            out0=np.array([a0,y0,z0])
            out1=np.array([a1,y1,z1])
            in0=np.array([x0,y0,AFTER])
            in1=np.array([x1,y1,AFTER])
            for v in (out0,out1):
                v[2]=min(v[2],AFTER-.0002)
            front=np.array([in1,in1*[-1,1,1],in0,in0*[-1,1,1]])
            back=np.array([out1,out1*[-1,1,1],out0,out0*[-1,1,1]])
            if normals(front[[[0,1,2],[2,1,3]]]).sum(0)[2]>1e-9:
                emit(parts,front,back,layer_color(y0),'Transom')

        return parts


class Bow:
    def __init__(self,source):
        self.source=source

    def build(self,ring):
        src=self.source
        parts=[]
        deck=O.MAIN_DECK_BASE
        low=float(ring[:,1].min())
        levels=np.unique(np.r_[low,ring[(ring[:,1]<deck+1e-6)&(ring[:,1]>low+1e-5),1].round(6),deck])
        levels=levels[np.r_[True,np.diff(levels)>1e-5]]
        # The inboard edge of each part stays on the same vertical bulkhead.
        # The 10 mm flat at the forward edge gives the stem an actual ABCD cap.
        guides=[(-2.70,101.768364),(-.81,102.54),(3.8,104.20),(6.55,105.15)]
        routes={}
        for y in levels:
            s=horizontal(src,float(y))
            z=max(FORE+.0005,float(s[:,:,1].max()))
            x0=float(width_of(ring,[y])[0])
            stem=min(.005,max(.00035,x0*.12))
            found=at_x(s,stem,1)
            if found is not None:
                z=max(FORE+.0005,found)
            route=[(FORE,x0),(z,stem)]
            for threshold,section in guides:
                if y<threshold-1e-7 or section>=z-.0005:
                    continue
                if abs(y-threshold)<1e-7:
                    head,tail=np.array(route).T
                    x=float(np.interp(section,head,tail))
                else:
                    x=float(src.width(src.section(section)[0],[y])[0])
                route.insert(-1,(section,max(x,stem)))
            routes[y]=np.array(route)
        self.deck_floor=routes[levels[-1]]
        for y0,y1 in zip(levels,levels[1:]):
            route0,route1=routes[y0],routes[y1]
            # Every shared horizontal edge follows the same polyline; at the
            # first band below an extra former the inserted point is collinear.
            z_planes=route0[:-1,0]
            rings=[]
            for z in z_planes:
                x0=float(np.interp(z,route0[:,0],route0[:,1]))
                x1=float(np.interp(z,route1[:,0],route1[:,1]))
                rings.append(np.array([[x0,y0,z],[x1,y1,z]]))
            rings.append(np.array([[route0[-1,1],y0,route0[-1,0]],
                                   [route1[-1,1],y1,route1[-1,0]]]))
            for a,b in zip(rings,rings[1:]):
                p=O.cell(a,b,0)
                inverted=p[[3,2,1,0,7,6,5,4]]
                if self.side_fit(inverted)<self.side_fit(p):
                    p=inverted
                emit(parts,p[:4],p[4:],layer_color(y0),'Stem and forefoot')
        return parts

    def side_fit(self,v):
        b=np.array([[.2,.2,.6],[.2,.6,.2],[.6,.2,.2],[1/3,1/3,1/3]])
        samples=(b@v[F[4:8]]).reshape(-1,3)
        return sum(float((abs(x)-self.source.width(self.source.section(float(z))[0],[y])[0])**2)
                   for x,y,z in samples)

    def foredeck(self,worlds,rows):
        deck=O.MAIN_DECK_BASE
        floor=self.deck_floor
        nodes=np.r_[floor[:,0],101.25,103.083672,104.2,105.05,106.08,106.50,106.78,106.894]
        nodes=np.unique(nodes[nodes>=FORE])
        plans=[]
        for z in nodes:
            if z<=floor[-1,0]:
                bx=float(np.interp(z,floor[:,0],floor[:,1]))
                by=deck
            else:
                bx=float(floor[-1,1])
                by=self.source.section(float(z))[1]
            base,rim,split,center=self.source.deck(float(z),bx,by)
            sx=min(split[0],bx,rim[0])
            plans.append(np.array([[rim[0],rim[1],z],[sx,split[1],z],[0,center[1],z],
                                   [base[0],base[1],z],[sx,base[1],z],[0,base[1],z]]))
        earlier=next(w for w,r in zip(worlds,rows) if r['band']==len(O.YS)+2 and w[4,2]<FORE+1e-5 and w[0,2]>=FORE-1e-5)
        p=join_ring(np.array([earlier]),FORE)
        inner_tip=max((v for v in p if abs(v[0])<1e-6),key=lambda a:a[1])
        middle_tip=max((v for v in p if v[0]>1e-6),key=lambda a:a[1])
        outboard=next(w for w,r in zip(worlds,rows) if r['band']==len(O.YS)+3 and w[4,2]<FORE+1e-5 and w[0,2]>=FORE-1e-5)
        p=join_ring(np.array([outboard]),FORE)
        rim=max(p,key=lambda a:a[0])
        if rim[1]<deck+1e-5:
            rim=max(p,key=lambda a:a[1] if a[0]>middle_tip[0]+1e-4 else 0)
        plans[0][0:3]=[rim,middle_tip,inner_tip]
        plans[0][4,0]=middle_tip[0]
        parts=[]
        for a,b in zip(plans,plans[1:]):
            for k in ([0,1,3,4],[1,2,4,5]):
                symmetric_part(parts,b[k],a[k],'Topsides','Foredeck crown')
        return parts


def write(kept,extra):
    OUT.mkdir(parents=True,exist_ok=True)
    root=ET.parse(BASE)
    ship=root.find('ship')
    old=ship.findall('part')
    groups_element=ship.find('partGroups')
    ship.remove(groups_element)
    for p in old:
        ship.remove(p)
    groups=defaultdict(list)
    records=[]
    next_id=max(int(p.get('instanceId')) for p in old)+1
    for q,p,r,zone in kept:
        old_id=r['id']
        label=r['group']
        if np.array_equal(q,O.f32_world(p)):
            part=deepcopy(p)
            ident=old_id
        else:
            ident=next_id
            next_id+=1
            part=serialize(ident,q,PAINT[label])
        ship.append(part)
        groups[label].append(ident)
        records.append({'id':ident,'old_id':old_id,'band':r['band'],'group':label,'zone':zone,'world':q.tolist()})
    for v,g,zone in extra:
        ident=next_id
        next_id+=1
        ship.append(serialize(ident,v,PAINT[g]))
        groups[g].append(ident)
        records.append({'id':ident,'group':g,'zone':zone,'world':v.tolist()})
    assert len(records)<=1200
    group=ET.SubElement(ship,'partGroups')
    for i,g in enumerate(PAINT,1):
        ids=groups[g]
        ET.SubElement(group,'group',name=g,ids=','.join(map(str,ids)),primary=str(ids[0]),hotkey=str(i))
    ship.set('description','GW96 | Rebuilt bow and stern from OBJ | 0.75 m black waterline')
    ET.indent(root)
    root.write(MODEL,encoding='utf-8',xml_declaration=True)
    (OUT/'ends_build.json').write_text(json.dumps({'source_sha256':sha(O.SOURCE),'baseline_sha256':sha(BASE),
          'model_sha256':sha(MODEL),'parts':len(records),'groups':dict(Counter(r['group'] for r in records)),
          'records':records},indent=2),encoding='utf-8')
    print('parts',len(records),Counter(r['zone'] for r in records),flush=True)


def main():
    p,v,r=load(BASE,BASE_MAP)
    src=SourceHull()
    a,b=join_ring(v,AFTER),join_ring(v,FORE)
    stern=Stern(src)
    bow=Bow(src)
    stem=bow.build(b)
    extra=stern.build(a)+stem+bow.foredeck(v,r)+quarterdeck(src,v,stern)+submerged_keel(src,v)+step_deck(v)
    kept=[]
    for w,row,cuts in clip_inner(v,r):
        if w[0,2]>AFTER+1e-5 and w[4,2]<QUARTER_JOIN-1e-5 and 18<=row['band']<=19:
            w=crop(w,QUARTER_JOIN,FORE)
            if w is None:
                continue
            cuts=[QUARTER_JOIN]
        if 20<=row['band']<=27 and w[0,2]<=STEP_BACK+1e-5:
            continue
        if w[:,1].max()<=KEEL_TOP+1e-5 and w[0,2]>KEEL_AFT and w[4,2]<KEEL_JOIN:
            for left,right in [(AFTER,KEEL_AFT),(KEEL_JOIN,FORE)]:
                sub=crop(w,left,right)
                if sub is not None and native.volume(sub,F)>1e-9:
                    kept.append((sub,p[row['id']-1],row,'Cut at bulkhead'))
            continue
        if 20<=row['band']<=27 and w[0,2]>STEP_BACK+1e-5 and w[4,2]<STEP_FORWARD-1e-5:
            sub=crop(w,STEP_FORWARD,FORE)
            if sub is not None and native.volume(sub,F)>1e-9:
                kept.append((sub,p[row['id']-1],row,'Cut at bulkhead'))
            continue
        if native.volume(w,F)>1e-10:
            kept.append((w,p[row['id']-1],row,'Kept' if not cuts else 'Cut at bulkhead'))
    print('kept',len(kept),'new',len(extra),flush=True)
    write(kept,extra)


if __name__=='__main__':
    main()
