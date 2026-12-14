from collections import Counter, defaultdict
from functools import lru_cache
import json
import xml.etree.ElementTree as ET

from build import D, F, SKILL_SCRIPTS, SOURCE, native, normals, serialize, sha
from preview import np
from verify import f32_world
from survey import load_obj
from scipy.optimize import brentq

BASE = D.parents[1]/'outputs/GW96_Hull_Solid/GW96_Hull_Solid.na'
OUT = D.parents[1]/'outputs/GW96_Hull_Stationed'
if (D/'baseline.na').is_file():
    BASE = D/'baseline.na'
    OUT = D/'output'
MODEL = OUT/'GW96_Hull_Stationed.na'
PAINT = {'Underwater hull':'673E38','Black waterline band':'101112','Topsides':'65727B','Deck and aft platforms':'899195'}
ZBOW = (98.,106.901)
YS = np.array([-6.81,-6.73,-6.62,-6.43,-6.13,-5.70,-5.15,-4.46,-3.63,-2.70,-1.70,-.81,0,.75,
               1.75,2.75,3.80,4.80,5.07,5.26,5.45,5.75,6.55,7.25,7.80,8.0156,8.175,8.2406,8.25,
               8.7,9.26,9.78,10.2,10.62,10.99])

# Repeated longitudinal rings and waterline controls read from the OBJ. The
# sloping authored bow rings seed station positions without tilting any seam.
SOURCE_RINGS = [-90,-85,-80,-75,-70,-65,-60,-50,-40,-30,-20,-10,0,10,20,30,40,50,60,70,
                79.716263,87.731636,92.912178,96.391754,101.768364,103.083672]
FEATURES = [-102.76,-102.00,-101.225,-100,-95,-88,-77.29339,-76.75426,-74,-71.3,-67.947,-67.492,
            95.225372,100.362137,100.806442,102.078102,104,105,106,106.7]
AFTER_DECK = (-76.75426,-76.45823,-71.89777,-70.81085,-67.94572)
MAIN_DECK_START = -67.492
MAIN_DECK_BASE = 7.25
DECK_INDEX = int(np.flatnonzero(YS==MAIN_DECK_BASE)[0])
SKEG_BAND = int(np.flatnonzero(YS==-3.63)[0])
SKEG_SUB_BANDS = (1000,1001)
SKEG_BREAK = -3.12
SKEG_SPAN = (-90.,-80.)


def cut(triangles, z):
    edges=np.array([[0,1],[1,2],[2,0]])
    front=triangles[:,edges[:,0],2]
    aft=triangles[:,edges[:,1],2]
    t,i=np.where((front<z)!=(aft<z))
    a,b=triangles[t,edges[i,0]],triangles[t,edges[i,1]]
    t=(z-a[:,2])/(b[:,2]-a[:,2])
    return (a+t[:,None]*(b-a))[:,:2].reshape(-1,2,2)


def transom_marks(source,y):
    q=cut(source.tris[:,:,[0,2,1]],float(y)+2e-7).reshape(-1,2)
    zs=np.unique(np.round(q[q[:,1]<-101.8,1],6))
    return [float(z) for i,z in enumerate(zs) if i==0 or z-zs[i-1]>3e-5]


class SourceHull:
    def __init__(self):
        v,f=load_obj(SOURCE)
        from build import outward_faces,fan
        self.vertices=np.array(v)
        faces,_=outward_faces(self.vertices,f)
        self.tris=self.vertices[fan(faces)]
        self.lo,self.hi=self.vertices[:,2].min(),self.vertices[:,2].max()
        n=normals(self.tris)
        up = n[:,1]>.63*np.linalg.norm(n,axis=1)
        self.roof_tris=self.tris[up & (self.tris[:,:,1].min(1)>MAIN_DECK_BASE-.015)]

    @lru_cache(None)
    def section(self,z):
        z_eval=float(np.clip(z,self.lo+2e-7,self.hi-2e-7))
        seg=cut(self.tris,z_eval)
        pts=seg.reshape(-1,2)
        low,high = pts[:,1].min(),pts[:,1].max()
        return seg,low,high

    def width(self,seg,heights):
        yy = np.asarray(heights)
        a,b=seg.transpose(1,0,2)
        dy=b[:,1]-a[:,1]
        dh=yy[:,None]-a[:,1]
        t=np.divide(dh,dy,out=np.full_like(dh,-2.),where=abs(dy)>1e-10)
        match=(t>=-1e-8)&(t<=1+1e-8)
        x=np.abs(a[:,0]+t*(b[:,0]-a[:,0]))
        exact=(abs(dh)<1e-7)&(abs(dy)<1e-10)
        same=np.maximum(abs(a[:,0]),abs(b[:,0]))
        return np.maximum(np.where(match,x,0),np.where(exact,same,0)).max(1)

    @lru_cache(None)
    def deck(self,z,base_x=None,base_y=None):
        if z==self.hi:
            y=self.vertices[self.vertices[:,2].argmax(),1]
            return np.array([[0,y],[0,y],[0,y],[0,y]])
        seg,low,high=self.section(z)
        y=max(MAIN_DECK_BASE,low) if base_y is None else base_y
        x=self.width(seg,[y])[0] if base_x is None else base_x
        floor_x=max(0,x)
        deck=cut(self.roof_tris,z)
        roof=deck.reshape(-1,2)
        if not len(roof):
            raise ValueError(('Missing deck section',z))
        rim=roof[np.abs(roof[:,0]).argmax()].copy()
        rim[0]=abs(rim[0])
        split=min(floor_x,rim[0])*.48
        a,b=deck.transpose(1,0,2)
        def top_at(x):
            for s in (x,-x):
                mask=((a[:,0]<s)!=(b[:,0]<s)) & (abs(b[:,0]-a[:,0])>1e-10)
                if mask.any():
                    vals=a[mask,1]+(s-a[mask,0])*(b[mask,1]-a[mask,1])/(b[mask,0]-a[mask,0])
                    return float(max(vals))
            return max(high,rim[1])
        return np.array([[floor_x,y],rim,[split,max(y,top_at(split))],[0.,max(y,top_at(0.))]])

    @lru_cache(None)
    def rings(self,z):
        seg,low,high=self.section(z)
        heights=np.clip(YS,low,high)
        x=self.width(seg,heights)
        if z==self.hi:
            x[:]=0
            heights[:]=self.vertices[self.vertices[:,2].argmax(),1]
        if z < -64.:
            # The upper aft steps have their own fixed planes. Feed their flat
            # landing from the actual continuous 8.25-m structure below.
            is_step=AFTER_DECK[0]<=z<=AFTER_DECK[-1]
            roof=min(high,8.25)
            if is_step:
                roof=8.25
            outside=heights>=roof
            x[outside]=self.width(seg,[roof])[0]
            heights[outside]=roof
            if is_step:
                x[outside]=np.maximum(x[outside],2.98848)
        if z>=MAIN_DECK_START and z<self.hi:
            deck=self.deck(z)
            coords=deck[:,1]
            heights[DECK_INDEX:]=np.clip(YS[DECK_INDEX:],coords[0],coords[-1])
            x[DECK_INDEX:]=np.interp(heights[DECK_INDEX:],np.maximum.accumulate(coords),deck[:,0])
        return np.c_[x,heights,np.full(len(heights),z)]


def layer_color(a,b,i):
    if YS[i+1]<=0:
        return 'Underwater hull'
    if YS[i]==0:
        return 'Black waterline band'
    # The uppermost taper forms the deck; near-vertical side slopes remain in hull grey.
    d=(b[1,:2]+a[1,:2]-a[0,:2]-b[0,:2])/2
    if d[0]<-2.5*abs(d[1]) and YS[i]>=4.80:
        return 'Deck and aft platforms'
    return 'Topsides'


def cell(a,b,i):
    mirror=np.array([-1,1,1])
    return np.array([b[i+1], b[i+1]*mirror,b[i],b[i]*mirror,
                     a[i+1],a[i+1]*mirror,a[i],a[i]*mirror])


def stations(source):
    z=np.r_[source.lo,SOURCE_RINGS,FEATURES,AFTER_DECK,source.hi,-64.]
    return sorted(set(x for x in z if source.lo<=x<=source.hi))


def aft_decks(index):
    a,b,c,d,e=AFTER_DECK
    width=2.98848
    levels=[[(a,8.25,width),(b,9.78745,width),(e,9.78745,width)],
            [(c,10.98745,2.26459),(d,10.98745,width),(e,10.98745,width)]]
    rows=[]
    for band, (bottom,specs) in enumerate(zip([8.25,9.78745],levels),len(YS)):
        for p,q in zip(specs,specs[1:]):
            a,b=[np.array([[x,bottom,z],[x,y,z]]) for z,y,x in (p,q)]
            rows.append((index,band,cell(a,b,0),'Deck and aft platforms'))
            index+=1
    return rows


def simplify_rail(z,points,mandatory,tolerance):
    keep=set(mandatory)
    def split(a,b):
        if b<=a+1:
            return
        k=(z[a+1:b]-z[a])/(z[b]-z[a])
        chord=points[a]+k[:,None]*(points[b]-points[a])
        errors=np.linalg.norm(points[a+1:b]-chord,axis=1)
        if errors.max()>tolerance:
            i=a+1+int(errors.argmax())
            keep.add(i)
            split(a,i)
            split(i,b)
    for a,b in zip(mandatory,mandatory[1:]):
        split(a,b)
    return np.array(sorted(keep))


def refined_grid(source,z):
    more=np.r_[np.arange(-103,-100,.09),np.arange(-100,-64,.22),np.arange(-64,81,1.45),
               np.arange(81,100,.50),np.arange(100,source.hi,.105)]
    mark={h:transom_marks(source,h) for h in (0.,.75)}
    ts=np.unique(np.r_[z,more[(more>source.lo)&(more<source.hi)],*mark.values()])
    top=np.array([source.rings(float(q)) for q in ts])
    roots=defaultdict(list)
    ext=top[:,[0,-1],1]
    for y in YS[1:-1]:
        for k,edge in enumerate(ext.T):
            near=np.flatnonzero((edge[:-1]<y)!=(edge[1:]<y))
            for i in near:
                if ts[i]>-80 and ts[i+1]<-64 and k==1:
                    continue
                if ts[i]>-100 and ts[i+1]<97 and not (k==0 and -96<ts[i]<-76):
                    continue
                u,v=ts[i:i+2]
                root=brentq(lambda s:source.rings(float(s))[[0,-1][k],1]-y,u,v,xtol=1e-7)
                if min(root-u,v-root)>5e-5:
                    roots[y].append(root)
    ts = np.unique(np.r_[ts,*roots.values()])
    return ts,np.array([source.rings(float(q)) for q in ts]),mark,roots


def finish_cell(p):
    if normals(p[F[:2]]).sum(0)[2]>1e-11:
        return p
    # A piece that terminates on a sloping stem is truncated by a submillimetre
    # vertical end plane so all ABCD caps have a real outward normal.
    span=p[0,2]-p[4,2]
    shift=min(.00020,.02*span)
    q=p.copy()
    q[:4]+=(q[4:]-q[:4])*(shift/span)
    return q


def skeg_cells(source,k,p,color):
    rings=[]
    for top,bottom in ((p[4],p[6]),(p[0],p[2])):
        z=float(top[2])
        if z in SKEG_SPAN:
            # Keep the first and last subsection outlines equal to the adjacent block.
            x=float(np.interp(SKEG_BREAK,[bottom[1],top[1]],[bottom[0],top[0]]))
        else:
            x=source.width(source.section(z)[0],[SKEG_BREAK])[0]
        rings.append(np.array([bottom,[x,SKEG_BREAK,z],top]))
    return [(k,s,cell(*rings,i),color) for i,s in enumerate(SKEG_SUB_BANDS)]


def build(source, z, tolerance):
    ts,raw,mark,roots=refined_grid(source,z)
    primary=sorted({int(np.where(ts==x)[0][0]) for x in (z[0],z[-1],*SOURCE_RINGS,-64.)})
    hold=sorted({int(np.where(ts==x)[0][0]) for x in z})
    rails=[]
    for i,y in enumerate(YS):
        # Preserve all major stations, tighter waterline and deck fits, and the
        # authored transom steps. Ancillary breaks can fall between major stations.
        keys=set(primary)
        keys.update(int(np.searchsorted(ts,x)) for x in mark.get(y,[]))
        keys.update(int(np.searchsorted(ts,x)) for x in roots.get(y,[]))
        if y>=4.8:
            keys.update(j for j in hold if -103<ts[j]<-64 or ts[j]>=99.)
        edge=raw[:,i,1]-y
        changes=np.flatnonzero((abs(edge[:-1])<1e-7)!=(abs(edge[1:])<1e-7))
        keys.update(int(min((j,j+1),key=lambda a:abs(edge[a]))) for j in changes if abs(ts[j+1]-ts[j])>.0001)
        local=.023 if y in (0.,.75) else tolerance*(.65 if y>=4.80 else 1.)
        rails.append(simplify_rail(ts,raw[:,i,:2],sorted(keys),local))

    data=[]
    for i in range(len(YS)-1):
        l,h=rails[i:i+2]
        iz=np.union1d(l,h)
        z1=ts[iz]
        if i>=DECK_INDEX:
            keep=z1<=MAIN_DECK_START
            z1=z1[keep]
            iz=iz[keep]
        rows=[]
        for j,r in [(i,l),(i+1,h)]:
            x=np.interp(z1,ts[r],raw[r,j,0])
            y=raw[iz,j,1]
            rows.append(np.c_[x,y,z1])
        rings=np.stack(rows,axis=1)
        rings[:,:,1]=np.clip(rings[:,:,1],YS[i],YS[i+1])
        rings[:,1,1]=np.maximum(rings[:,0,1],rings[:,1,1])
        collapsed=rings[:,1,1]-rings[:,0,1]<1e-8
        rings[collapsed,1,0]=rings[collapsed,0,0]
        for k,(a,b) in enumerate(zip(rings,rings[1:])):
            if max(a[1,1]-a[0,1],b[1,1]-b[0,1])<2e-6:
                continue
            p=cell(a,b,0)
            vol=native.volume(p,F)
            if vol>1e-9:
                color=layer_color(a,b,i)
                if i==SKEG_BAND and SKEG_SPAN[0]<=p[4,2]<p[0,2]<=SKEG_SPAN[1]:
                    data.extend(skeg_cells(source,k,p,color))
                else:
                    data.append((k,i,finish_cell(p),color))
            elif vol<-1e-9:
                raise ValueError(('inverted cell',k,i,vol))
    data.extend(aft_decks(0))
    start=int(np.searchsorted(ts,MAIN_DECK_START))
    upper=ts[start:]
    base_rail=rails[DECK_INDEX]
    fx=np.interp(upper,ts[base_rail],raw[base_rail,DECK_INDEX,0])
    fy=np.interp(upper,ts[base_rail],raw[base_rail,DECK_INDEX,1])
    roof=np.array([source.deck(float(q),float(x),float(y)) for q,x,y in zip(upper,fx,fy)])
    required={0,len(upper)-1}
    required.update(int(i)-start for i in base_rail if i>=start)
    required.update(int(i)-start for i in primary if i>=start)
    required.update(int(i)-start for i in hold if i>=start and ts[i]>99)
    keep=simplify_rail(upper,roof.reshape(len(roof),-1),sorted(required),tolerance*.70)
    for k,(ia,ib) in enumerate(zip(keep,keep[1:])):
        def section(i,zone):
            (base_x,y),(rim_x,rim_y),(split_x,split_y),(_,top_y)=roof[i]
            z=upper[i]
            sx=min(split_x,base_x,rim_x)
            if zone==0:
                return np.array([[sx,split_y,z],[0,top_y,z],[sx,y,z],[0,y,z]])
            return np.array([[rim_x,rim_y,z],[sx,split_y,z],[base_x,y,z],[sx,y,z]])
        for zone in range(2):
            a,b=section(ia,zone),section(ib,zone)
            world=np.r_[b,a]
            if native.volume(world,F)<=1e-8:
                continue
            data.append((k,len(YS)+2+zone,finish_cell(world),'Topsides'))
            mirror=world[[1,0,3,2,5,4,7,6]]*[-1,1,1]
            data.append((k,len(YS)+4+zone,finish_cell(mirror),'Topsides'))
    return data,rails


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    source=SourceHull()
    z=stations(source)
    for tolerance in (.085,.092,.105,.12,.17,.23):
        cells,rails=build(source,z,tolerance)
        print('candidate',tolerance,len(cells),len(z)-1,Counter(g for _,_,_,g in cells),flush=True)
        if len(cells)<=1200:
            break
    if len(cells)>1200:
        raise ValueError('Parts above limit')
    tree=ET.parse(BASE)
    ship=tree.find('ship')
    for p in ship.findall('part')+ship.findall('partGroups'):
        ship.remove(p)
    ship.set('description','GW96 | Vertical transverse sections and horizontal layers | Solid 701 | Y=0..0.75')
    groups=defaultdict(list)
    rows=[]
    for index,(k,i,v,g) in enumerate(cells,1):
        p=serialize(index,v,PAINT[g])
        ship.append(p)
        groups[g].append(index)
        rows.append({'id':index,'station':k,'band':i,'group':g,'world':v.tolist()})
    e=ET.SubElement(ship,'partGroups')
    for n,name in enumerate((g for g in PAINT if g in groups),1):
        ids=groups[name]
        ET.SubElement(e,'group',name=name,hotkey=str(n),primary=str(ids[0]),ids=','.join(map(str,ids)))
    ET.indent(tree)
    tree.write(MODEL,encoding='utf-8',xml_declaration=True)
    report={'model_sha256':sha(MODEL),'baseline_sha256':sha(BASE),'source_sha256':sha(SOURCE),'major_station_candidates_z_m':z,
            'fitting_tolerance_m':tolerance,
            'source_derived_station_z_controls_m':SOURCE_RINGS,'layer_planes_y_m':YS.tolist(),
            'part_count':len(rows),'groups':{g:len(ids) for g,ids in groups.items()},'records':rows}
    (OUT/'station_build.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
