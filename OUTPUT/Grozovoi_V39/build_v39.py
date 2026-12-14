from collections import Counter
from copy import deepcopy
from math import degrees, atan2
from pathlib import Path
import json

from source_v39 import B, D, ET, N, OBJ, PETRO, SOURCE, BASE, bounds, components, digest, group_ids, obj, np, read, write_json
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation
from shapely.geometry import Point
from shapely.ops import nearest_points

MODEL = D/'Grozovoi_V39.na'
STEEL = '536572'
DARK = '475461'
HULL = '17202B'
UPPER = 'Upper Screens'
DECK = 'Deck'
FITTINGS = 'Hull Fittings'
LADDER_CODES = {28,929,*range(791,798),*range(856,861)}


def fmt(x):
    return N.fmt(x,8)


def normal(v):
    v = np.asarray(v,dtype=float)
    return v/np.linalg.norm(v)


def part_base(code,color,armor,physics=False):
    p=ET.Element('part',id=str(code),instanceId='0')
    if not physics:
        p.set('ignorePhysics','true')
    return p


def attributes(part, position, angles, scale, color, armor):
    for tag,value in (('position',position),('rotation',angles),('scale',scale)):
        ET.SubElement(part,tag,**dict(zip('xyz',map(fmt,value))))
    ET.SubElement(part,'color',hex=color,gloss='0')
    ET.SubElement(part,'armor',value=str(armor))
    return part


def taper(z0,z1,base,top0,top1,w0,w1,color=STEEL,position=(0.,0.),spread0=0.,spread1=0.):
    h=top0-base
    hs=(top1-base)/h
    assert z1>z0 and h>0 and 0<hs<=1.000002
    part=part_base(0,color,8)
    data=dict(length=z1-z0,height=h,frontWidth=w1,backWidth=w0,frontSpread=spread1,backSpread=spread0,
              upCurve=0,downCurve=0,heightScale=hs,heightOffset=(hs-1)*.5)
    ET.SubElement(part,'data',**{k:fmt(v) for k,v in data.items()})
    return attributes(part,(position[0],base+h/2,(z0+z1)/2+position[1]),(0,0,0),(1,1,1),color,8)


def box(center, size, color, yaw=0.):
    w,h,d=size
    part=taper(-d/2,d/2,-h/2,h/2,h/2,w,w,color)
    B.set_xyz(part,'position',center)
    B.set_xyz(part,'rotation',[0,yaw,0])
    return part


def stock(code,p,rot,scale,color=DARK,armor=5):
    return attributes(part_base(code,color,armor),p,rot,scale,color,armor)


def plate(front, rear, color=STEEL):
    v=np.asarray([*front,*rear],float)
    if v[:4,2].mean()<v[4:,2].mean():
        v=v[[4,6,5,7,0,2,1,3]]
    if N.volume(v,N.F)<0:
        v=v[[0,2,1,3,4,6,5,7]]
    assert N.volume(v,N.F)>1e-8 and v[:4,2].mean()>v[4:,2].mean()+1e-7
    return N.make_vertex_hull(0,v,color=color,armor=8,physics=False,decimals=8)


def horizontal_quad(rear,front,y0,y1,color=STEEL):
    def end(p):
        a,b=sorted(p,key=lambda point:point[0])
        return [[a[0],y0,a[1]],[b[0],y0,b[1]],[a[0],y1,a[1]],[b[0],y1,b[1]]]
    return plate(end(front),end(rear),color)


class Ship:
    def __init__(self):
        self.root,self.ship,self.parts=read(BASE)
        self.groups=group_ids(self.ship)
        self.assignments={g.get('name'):g for g in self.ship.findall('partGroups/group')}
        self.next_id=max(self.parts)+1
        self.added={}
        self.changed={}

    def put(self,part,group,category,source):
        i=self.next_id
        self.next_id+=1
        part.set('instanceId',str(i))
        self.ship.insert(0,part)
        self.parts[i]=part
        self.groups[group].append(i)
        self.added[i]={'category':category,'source':source,'native_id':part.get('id')}
        return i

    def replace(self,i,replacement,source):
        old=self.parts[i]
        replacement.set('instanceId',str(i))
        self.ship.insert(list(self.ship).index(old),replacement)
        self.ship.remove(old)
        self.parts[i]=replacement
        self.changed[i]=source

    def export(self):
        for name,g in self.assignments.items():
            g.set('ids',','.join(map(str,self.groups[name])))
        self.ship.set('description','Grozovoi V39 | Mast, access and deck fittings')
        ET.indent(self.root,space='  ')
        ET.ElementTree(self.root).write(MODEL,encoding='utf-8',xml_declaration=True)


def height(tris,xz):
    q=np.atleast_2d(xz)
    if not len(tris):
        return np.full(len(q),-np.inf)
    return B.exterior(q,tris[:,:,[1,0,2]],1.)


def limit_y(tris,y, tol_low=.18,tol_hi=.035):
    return tris[(tris[:,:,1].max(1)>=y-tol_low)&(tris[:,:,1].min(1)<=y+tol_hi)]


def span(a,t):
    return (np.asarray(a[0])*(1-t)+np.asarray(a[1])*t)


def mast_end(t,upper):
    v=np.unique(t.reshape(-1,3),axis=0)
    y=(v[:,1].max() if upper else v[:,1].min())
    q=v[abs(v[:,1]-y)<.0001]
    p=(q.min(0)+q.max(0))/2
    return p, float(np.max(np.linalg.norm(q[:,[0,2]]-p[[0,2]],axis=1)))


def add_masts(s, c, roofs):
    def rod(a,b,r0,r1,why,i=None,paint=STEEL):
        part=N.make_round_hull(0,a,r0,b,r1,color=paint,armor=8,physics=False,decimals=8)
        return s.put(part,UPPER,'mast',why) if i is None else s.replace(i,part,why)

    fore_a,fore_ra=mast_end(c['midfront436'],False)
    fore_b,fore_rb=mast_end(c['midfront436'],True)
    fore_a[1]-=.024
    fore_b[1]+=.037
    rod(fore_a,fore_b,(fore_ra+.15)/2,(fore_rb+.15)/2,'midfront436',13611,HULL)

    a,b=(mast_end(c['midback278'],upper) for upper in (False,True))
    aft_a, ra = a
    aft_b, rb = b
    aft_a[1]=float(height(limit_y(roofs,5.9535),aft_a[[0,2]])[0])-.034
    aft_b[1]=18.395
    rod(aft_a,aft_b,ra*.97,rb,'midback278',13612,HULL)

    leg_points = []
    for side in (-1,1):
        # Both legs in source 123 share the same small upper section.
        v=np.unique(c['midback123'].reshape(-1,3),axis=0)
        low=v[(v[:,0]*side>2.4)&(v[:,1]<6.)]
        foot=low.mean(0)
        top=v[v[:,1]>15.17].mean(0)
        foot[1]=float(height(limit_y(roofs,5.9535),foot[[0,2]])[0])-.04
        top[1]+=.057
        rod(foot,top,.213,.154,'midback123')
        leg_points.append(foot.tolist())

    # Short tapered yoke from the two OBJ horizontal sections. Its center follows the mast rake.
    trunk=c['midback100']
    p0,p1=mast_end(trunk,False)[0],mast_end(trunk,True)[0]
    raw=N.make_round_hull(0,p0,.94,p1,.60,color=STEEL,armor=8,physics=False,decimals=8)
    raw.find('data').set('upCurve','.44')
    raw.find('data').set('downCurve','.44')
    B.set_xyz(raw,'scale',[1.,.51,1.])
    s.put(raw,UPPER,'mast','midback100')

    yards={}
    for k in ('midfront309','midfront218','midback138','midback104'):
        t=c[k]; v=np.unique(t.reshape(-1,3),axis=0)
        middle=v.mean(0)
        _,_,basis=np.linalg.svd(v-middle,full_matrices=False)
        u=(v-middle)@basis[0]
        a,b=middle+min(u)*basis[0],middle+max(u)*basis[0]
        radii=np.linalg.norm(v-middle-u[:,None]*basis[0],axis=1)
        radius=float(np.clip(np.quantile(radii,.63),.038,.077))
        rod(a,b,radius,radius*.79,k)
        yards[k]=(a,b)

    a,b=yards['midfront218']
    joint=max((a,b),key=lambda q:q[2])
    rod([0.,22.78,13.548],joint+[0.,0.,-.026],.104,.066,'midfront47, fore yard root')
    a,b=yards['midback138']
    joint=max((a,b),key=lambda q:q[2])
    rod([0.,17.16,-20.32],joint+[0.,0.,-.024],.086,.054,'midback138, aft yard root')

    for side,key in ((1,'midfront158'),(-1,'midfront216')):
        y0,y1=15.778,(21.835 if side>0 else 21.71)
        x0,x1=side*.200,side*.176
        z=13.633
        front=[[x0-.060,y0,z+.078],[x0+.060,y0,z+.078],[x1-.054,y1,z+.058],[x1+.054,y1,z+.058]]
        rear=[[x0-.060,y0,z-.052],[x0+.060,y0,z-.052],[x1-.054,y1,z-.045],[x1+.054,y1,z-.045]]
        s.put(plate(front,rear),UPPER,'mast',key)

    # The center yokes below both mast platforms meet the floor rather than ending at the rail level.
    for center,size,key in (([0.,21.615,14.63],[.17,.405,1.95],'midfront527'),
                            ([0.,18.208,-20.92],[.076,.241,1.10],'midback661')):
        s.put(box(center,size,STEEL),UPPER,'mast',key)

    web=deepcopy(s.parts[13560])
    world,_=N.mesh(web)
    sel=(world[:,1]>10.4)&(world[:,2]<14.)
    assert sel.sum()==2
    world[sel,2]=14.642
    local=((world-B.xyz(web,'position'))@N.rotation(web.find('rotation')))/B.xyz(web,'scale')
    node=web.find('vertexData')
    for key,row in zip(N.PRE,local,strict=True):
        for axis,value in zip('xyz',row,strict=True):
            node.set(key+axis,fmt(value))
    s.replace(13560,web,'Clear the fore tower web at the OBJ ladder channel')
    for y in (8.79,9.57):
        z=15.18+(14.642-15.18)*(y-7.868)/(10.444-7.868)
        rod([0,y,z+.028],[0,y,14.626],.032,.032,'Fore bridge ladder wall bracket')
    for y in (16.42,17.70):
        mz=np.interp(y,[aft_a[1],aft_b[1]],[aft_a[2],aft_b[2]])
        rod([0,y,mz+.105],[0,y,-19.982],.034,.033,'Aft mast upper ladder wall bracket')
    return {'fore_axis':[fore_a.tolist(),fore_b.tolist()],'aft_axis':[aft_a.tolist(),aft_b.tolist()],
            'aft_leg_feet':leg_points}


def breakwater(s,c,deck):
    t=c['bow1']
    assert len(t)==194
    # Hand-shared stations fitted to the OBJ crest. The center rounds into the wings,
    # followed by their almost straight run and the small turned-in ends.
    xx=np.array([-5.21,-5.14,-2.34,-1.46,-.75,0.,.75,1.46,2.34,5.14,5.21])
    zz=np.interp(abs(xx),[0,.75,1.46,2.34,5.14,5.21],[52.503,52.394,52.064,51.363,48.593,48.523])
    crest=np.interp(abs(xx),[0,.75,1.46,2.34,5.14,5.21],[5.958,5.952,5.933,5.886,5.714,5.690])
    path=np.c_[xx,zz]
    tangents=np.diff(path,axis=0)
    normals=np.array([normal([-d[1],d[0]]) for d in tangents])
    miters=np.vstack([normals[0],(normals[:-1]+normals[1:])*.5,normals[-1]])
    low=path.copy()
    low[:,1]-=.19
    inner=path-miters*.083
    inner_low=low-miters*.083
    y0=height(deck,low)-.023
    y1=height(deck,inner_low)-.023
    assert np.isfinite(y0).all() and np.isfinite(y1).all()
    faces=[]
    for j in range(len(path)-1):
        a,b=j,j+1
        def nodes(lower,upper,base):
            return [[lower[i,0],base[i],lower[i,1]] for i in (a,b)]+[[upper[i,0],crest[i],upper[i,1]] for i in (a,b)]
        front,rear=nodes(low,path,y0),nodes(inner_low,inner,y1)
        part=plate(front,rear)
        faces.append(s.put(part,DECK,'breakwater','bow1'))
    braces=[]
    for j,ratios in ((1,(.21,.51,.81)),(8,(.19,.49,.79)),(2,(.43,)),(7,(.57,))):
        a,b=path[j:j+2]
        tangent=normal(b-a)
        back=-normals[j]
        for f in ratios:
            roof=span(path[j:j+2],f)
            head=roof+back*.067
            heel=span(low[j:j+2],f)+back*.062
            toe=heel+back*.545
            yh=float(span(crest[j:j+2],f))-.095
            stations=[]
            for displacement in (-.037,.037):
                q=np.array([heel,head,toe])+displacement*tangent
                ht=height(deck,q[[0,2]])
                assert np.isfinite(ht).all()
                stations.append([[q[0,0],ht[0]-.019,q[0,1]],[q[2,0],ht[1]-.019,q[2,1]],
                                 [q[1,0],yh,q[1,1]],[q[2,0],ht[1]+.043,q[2,1]]])
            braces.append(s.put(plate(*stations),DECK,'breakwater brace','bow382/383; Petro transverse brace method'))
    return {'panels':faces,'braces':braces,'wing_tip_z_m':float(zz[-1]),'crest_y_m':float(max(crest))}


def after_turret(s,c,deck):
    lo,hi=bounds(c['stern12'])
    assert -53.7<lo[2]<-53.6 and 5.84<hi[1]<5.86
    # Piece 0 can vary both widths and the front height. Four shared stations
    # carry the bevelled aft corners, roof and forward ramp in one continuous volume.
    stations=[(-53.6925,3.516,5.783),(-53.547,3.930,5.8455),(-52.731,4.533,5.8455),
              (-51.0015,4.533,5.8455),(-49.419,4.239,3.665)]
    ids=[]
    base=3.603
    for (a,w0,h0),(b,w1,h1) in zip(stations,stations[1:]):
        if h1<=h0:
            p=taper(a,b,base,h0,h1,w0,w1,STEEL)
        else:
            p=taper(-b,-a,base,h1,h0,w1,w0,STEEL)
            B.set_xyz(p,'position',B.xyz(p,'position')*[1,1,-1])
            B.set_xyz(p,'rotation',[0,180,0])
        ids.append(s.put(p,DECK,'aft deck rise','stern12'))
    return {'ids':ids,'stations':stations,'deck_height_at_base_m':height(deck,[[0,-52.73]])[0]}


def mount_ladder(lo,hi,facing,code,width,depth=.95,color=DARK):
    nominal={28:1.55,791:1.,792:2.,793:2.,794:3.,795:3.,796:3.,797:5.,
             856:1.,857:3.,858:5.,859:1.,860:1.}
    a,b=np.asarray(lo),np.asarray(hi)
    up=normal(b-a)
    side=normal(np.cross(up,facing))
    outward=np.cross(side,up)
    rot=Rotation.from_matrix(np.stack([side,up,outward],axis=1)).as_euler('zxy',degrees=True)[[1,2,0]]
    y=np.linalg.norm(b-a)/nominal[code]
    if code==28:
        return stock(code,(a+b)/2+outward*.112,rot,[width/.80557,y,depth],color)
    return stock(code,a,rot,[width/.42,y,depth],color)


def ladders(s,m,stock_mesh):
    routes=[]
    def run(a,b,normal_,style,source,width=.42):
        a,b=np.asarray(a,float),np.asarray(b,float)
        length=np.linalg.norm(b-a)
        nominal={856:1.,857:3.,858:5.,859:1.,860:1.}
        cuts=np.r_[0,np.cumsum([nominal.get(x,1.) for x in style])]
        cuts/=cuts[-1]
        ids=[]
        for j,code in enumerate(style):
            a0,b0=span((a,b),cuts[j]),span((a,b),cuts[j+1])
            ids.append(s.put(mount_ladder(a0,b0,normal_,code,width),UPPER,'ladder',source))
        routes.append({'source':source,'ids':ids,'bottom':a.tolist(),'top':b.tolist(),'length_m':float(length)})

    # Stock wall standoffs are oriented aft on the foremast and forward on the aft mast.
    run([0,15.78,13.414],[0,21.995,13.334],[0,0,-1],[858,860],'midfront252/253, lower foremast')
    run([0,22.021,13.345],[0,24.110,13.151],[0,0,-1],[792],'midfront252/253, upper foremast')
    run([0,10.555,14.674],[0,15.765,14.657],[0,0,-1],[858,859],'midfront265/266, bridge tower')
    run([0,8.33,14.665],[0,10.513,14.633],[0,0,-1],[793],'midfront263/264, lower bridge')
    run([0,5.986,14.665],[0,8.263,14.611],[0,0,-1],[792],'midfront458/459, main access')
    run([0,5.9535,-19.228],[0,12.766,-19.766],[0,0,1],[858,857],'midback290/291, aft mast foot')
    run([0,12.789,-19.714],[0,15.258,-19.942],[0,0,1],[795],'midback290/291, mast yoke')
    run([0,15.290,-19.969],[0,18.481,-19.992],[0,0,1],[796],'midback288/289, aft mast top')
    run([0,5.954,-29.312],[0,8.243,-29.176],[0,0,1],[793],'midback312/313')

    for side in (-1,1):
        run([side*1.91,10.536,15.392],[side*1.91,12.696,15.395],[0,0,-1],[792],
            'midfront444–447, bridge wing')
        run([side*3.035,3.78,31.199],[side*3.035,5.943,31.199],[side,0,0],[793],
            'midfront460–463, forward gun deck access')
        run([side*3.054,3.64,-36.015],[side*3.054,5.90,-36.015],[side,0,0],[28],
            'midback226/227, after deckhouse footholds',.48)
        for y in (8.96,9.28):
            rotation=[0,180,0]
            p=stock(929,[side*.50,y,12.095],rotation,[.49,1.,.86])
            s.put(p,UPPER,'ladder','midfront159, landing handholds')
    return routes


def stock_rail(a,b,short=False):
    delta=b-a
    length=float(np.linalg.norm(delta))
    options=np.array([1,2,3,5,3,6,9,15],float)
    counts=np.array([1,2,3,5,1,2,3,5])
    j=int(np.argmin(np.log(length/options)**2+2*np.maximum(length/counts-2.7,0)**2))
    angle=[-degrees(atan2(delta[1],np.hypot(delta[0],delta[2]))),degrees(atan2(delta[0],delta[2])),0]
    return stock((808 if short else 800)+j,(a+b)/2,angle,[.72,1.01,length/options[j]])


def linked_rail(t):
    points,ic=np.unique(t[:,:,[0,2]].reshape(-1,2).round(6),axis=0,return_inverse=True)
    heads=list(range(len(points)))
    def root(i):
        while heads[i]!=i:
            i=heads[i]
        return i
    for a,b in cKDTree(points).query_pairs(.038):
        heads[root(a)]=root(b)
    tags=np.array([root(j) for j in range(len(points))])
    clusters={j:points[tags==j].mean(0) for j in np.unique(tags)}
    graph={j:set() for j in clusters}
    for tri in tags[ic].reshape(-1,3):
        for a,b in zip(tri,np.roll(tri,1)):
            if a!=b:
                graph[a].add(b);graph[b].add(a)
    while graph:
        seed=next((i for i,q in graph.items() if len(q)==1),next(iter(graph)))
        chain=[seed]
        prior=None
        while True:
            out=sorted(graph[chain[-1]]-({prior} if prior is not None else set()))
            possible=[k for k in out if k not in chain]
            if not possible:
                if seed in out and len(chain)>2:
                    chain.append(seed)
                break
            prior=chain[-1]
            chain.append(possible[0])
        for i in set(chain):
            for j in graph[i]:
                if j not in chain:
                    graph[j].remove(i)
            graph.pop(i)
        if len(chain)>1:
            yield np.array([clusters[i] for i in chain])


def fore_rails(s,m,roof,stock_mesh):
    rails=[]
    for key,y in (('midfront55',8.3355),('midfront58',8.3355),('midfront113',8.3355),
                  ('midfront448',8.844),('midfront449',8.844),('midfront257',10.5455),
                  ('midfront258',10.5455),('midfront96',15.792)):
        target=roof[np.max(np.abs(roof[:,:,1]-y),axis=1)<.004]
        poly=B.outline(target)
        safe=poly.buffer(-.050,quad_segs=8)
        for ref in linked_rail(m[key]):
            placed=[]
            for q in ref:
                p=Point(q)
                if not safe.covers(p):
                    nearest=nearest_points(p,safe)[1]
                    if nearest.distance(p)>.41:
                        continue
                    q=np.array(nearest.coords[0])
                if len(placed)==0 or np.linalg.norm(q-placed[-1])>.105:
                    placed.append(q)
            ids=[]
            for a,b in zip(placed,placed[1:]):
                if not B.corridor(poly,np.stack([a,b]),.020)[0]:
                    continue
                # Keep a ladder aperture at the center of the bridge access landing.
                if key=='midfront96' and np.sign(a[0])!=np.sign(b[0]) and min(a[1],b[1])<13.35:
                    continue
                p=stock_rail(np.array([a[0],y-.021,a[1]]),np.array([b[0],y-.021,b[1]]),key=='midfront96')
                v,_=stock_mesh[p.get('id')]
                foot=B.world(p,v[np.abs(v[:,1])<1e-5])
                if not np.isfinite(height(target,foot[:,[0,2]])).all():
                    continue
                ids.append(s.put(p,UPPER,'fore railing',key))
            if ids:
                rails.append({'source':key,'ids':ids,'deck_y_m':y})
    return rails


def cut_section(t,x):
    vertices=[]
    for a,b in zip(t.reshape(-1,3),np.roll(t,-1,axis=1).reshape(-1,3)):
        if abs(a[0]-x)<.00001:
            vertices.append(a)
        if (a[0]-x)*(b[0]-x)<0:
            vertices.append(a+(b-a)*(x-a[0])/(b[0]-a[0]))
    return np.array(vertices)


def ammo_shelves(s,c,deck):
    # This is the almost horizontal floor of the OBJ AA bridge, beneath its outer walls.
    t=c['midback2']
    rows=t[np.max(np.abs(t[:,:,1]-5.9025),axis=1)<.002]
    poly=B.outline(rows).simplify(.036)
    outline=np.array(poly.exterior.coords)
    xs=np.array([-7.284,-4.506,-1.503,1.503,4.506,7.284])
    profile=[]
    for x in xs:
        slice_=poly.intersection(B.LineString([(x,-13),(x,1)]))
        cc=B.sh.get_coordinates(slice_)
        if not len(cc):
            x=np.sign(x)*(abs(x)-.017)
            cc=B.sh.get_coordinates(poly.intersection(B.LineString([(x,-13),(x,1)])))
        profile.append((x,float(cc[:,1].min()),float(cc[:,1].max())))
    # Avoid narrow wedge tessellation. Each span is a native solid with two opposite Z faces.
    for j,((x0,z0,z1),(x1,z2,z3)) in enumerate(zip(profile,profile[1:])):
        s.put(horizontal_quad([[x0,z0],[x1,z2]],[[x0,z1],[x1,z3]],5.8035,5.9025),UPPER,
              'ammo support','midback2, AA gallery floor')
    # Source 90 is the transverse structural pedestal of the AA gallery.
    for side in (-1,1):
        a=np.array([1.681*side,3.488,-6.738])
        b=np.array([4.818*side,5.824,-6.738])
        bearing=N.make_round_hull(0,a,.524,b,.483,color=HULL,armor=9,physics=False,decimals=8)
        bearing.find('data').set('upCurve','0')
        bearing.find('data').set('downCurve','0')
        s.put(bearing,UPPER,'ammo support','midback90, gallery bearing')
    s.put(box([0.,4.64,-6.738],[3.38,2.49,2.79],HULL),UPPER,'ammo support','midback90, centre trunk')
    for side in (-1,1):
        for zz in (-9.72,-3.76):
            c0=np.array([5.924*side,5.827,zz])
            c1=np.array([5.10*side,5.21,(-8.45 if zz<-6 else -5.09)])
            p=N.make_round_hull(0,c1,.065,c0,.065,color=STEEL,armor=8,physics=False,decimals=8)
            p.find('data').set('upCurve','0')
            p.find('data').set('downCurve','0')
            s.put(p,UPPER,'ammo support','midback2, under-gallery brace')


def ammo_orientation(t):
    v=np.unique(t.reshape(-1,3).round(6),axis=0)
    lo,hi=v[:,1].min(),v[:,1].max()
    upper=v[v[:,1]>hi-.00002][:,[0,2]]
    v0=upper.mean(0)
    _,_,direction=np.linalg.svd(upper-v0,full_matrices=False)
    lateral=direction[0]
    if lateral[0]<0:
        lateral=-lateral
    forward=lateral[::-1]*[-1,1]
    ext=np.ptp((upper-v0)@np.stack([lateral,forward],axis=1),axis=0)
    angle=degrees(atan2(forward[0],forward[1]))
    return v0, lateral, forward, angle, ext,lo,hi


def ammunition(s,c,objects,roof,deck):
    ammo_shelves(s,c,deck)
    stations=[]
    for k,t in objects.items():
        if not k.startswith('rm066_ammunition_box_'):
            continue
        xz,u,v,angle,size,lo,hi=ammo_orientation(t)
        w,d=size
        assert .91<w<1.01 and .48<d<.55
        ids=[]
        def add(off,y,depth,shade,category='ammunition locker'):
            xyz=xz+off[0]*u+off[1]*v
            p=box([xyz[0],y,xyz[1]],depth,shade,angle)
            ids.append(s.put(p,UPPER,category,k))
        if lo>7.0:
            m='midfront153' if xz[0]>0 else 'midfront154'
            low,top=bounds(c[m])
            add([0,0],7.804,[w+.020,.151,d+.018],STEEL,'ammo support')
            # Source side fittings are a short overhanging seat on the deckhouse wall.
            # These two gussets reach the existing deckhouse shell below the seat.
            for sign in (-1,1):
                pp=xz+u*(sign*.34)
                top=[pp[0],7.806,pp[1]]
                bottom=[pp[0]-np.sign(xz[0])*.54,6.464,pp[1]]
                g=N.make_round_hull(0,bottom,.051,top,.056,color=STEEL,armor=7,physics=False,decimals=8)
                g.find('data').set('upCurve','0');g.find('data').set('downCurve','0')
                ids.append(s.put(g,UPPER,'ammo support',m))
        elif lo>5.98:
            add([0,0],(5.901+lo+.006)/2,[w+.075,lo+.006-5.901,d+.070],STEEL,'ammo support')
        base=lo+.091
        top=hi-.094
        add([0,0],(top+base)/2,[w,top-base,d],'24282A')
        add([0,0],(hi+top)/2,[w+.017,hi-top,d+.023],'1C252B')
        for off in (-.386,.386):
            add([off,0],lo+.055,[.032,.112,d-.025],DARK)
            add([off,d/2+.003],(lo+top)/2,[.022,top-lo,.018],STEEL)
        add([0,d/2+.004],top+.004,[w+.017,.022,.022],STEEL)
        stations.append({'source':k,'ids':ids,'center_xz':xz.tolist(),'heading':angle,'vertical_m':[lo,hi]})
    assert len(stations)==12
    return stations


def build():
    assert digest(BASE)==digest(SOURCE)
    c=components(); objects=obj()
    s=Ship()
    floor=B.triangles(s.parts,s.groups[DECK])
    roof=np.concatenate([floor,B.triangles(s.parts,s.groups[UPPER])])
    with np.load(D/'Stock_Deck_Fittings.npz') as assets:
        stock_mesh={k[1:]:(assets[k],assets['f'+k[1:]]) for k in assets.files if k.startswith('v')}|B.PREFABS
    _,_,petro=read(PETRO)
    assert petro
    report={'input_sha256':digest(BASE),'obj_sha256':digest(OBJ),'obj_uniform_scale':15,'petro_sha256':digest(PETRO),
            'masts':add_masts(s,c,roof),'breakwater':breakwater(s,c,floor),'aft_rise':after_turret(s,c,floor),
            'ladders':ladders(s,c,stock_mesh),'fore_rails':fore_rails(s,c,roof,stock_mesh),
            'ammunition':ammunition(s,c,objects,roof,floor)}
    s.export()
    report.update({'added':s.added,'changed':s.changed,'sha256':digest(MODEL),'part_count':len(s.parts)})
    write_json(D/'Build.json',report)
    print('built',len(s.parts),Counter(v['category'] for v in s.added.values()),'rails',report['fore_rails'],flush=True)


if __name__=='__main__':
    build()
