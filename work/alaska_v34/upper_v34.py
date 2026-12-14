from survey_v34 import native, np, xml_xyz
from layout import unit
from sculpt import Decks, ids


LIGHT='828D8E'
STEEL='777C7A'
DETAIL='6C777A'
DARK='545D60'
GRATE='687174'
SIGNAL='7B8587'


def frame_toward(n):
    n=unit(n)
    return np.column_stack((np.cross([0,1,0],n),[0,1,0],n))


def grate(b,label,x0,x1,z0,z1,y,source):
    l=z1-z0
    k=max(345,min(349,344+round(l)))
    return b.fit(k,label,[(x0+x1)*.5,y-.031,(z0+z1)*.5],[x1-x0,.062,l],
                 color=GRATE,source=source,physics=True)


def closed_rails(b,outline,y,source,omit=()):
    points=[[x,y-.012,z] for x,z in outline]
    for i,(a,c) in enumerate(zip(points,points[1:]+points[:1])):
        if i not in omit:
            b.rail('Mast platform railing',a,c,.83,source)


def leg_at(b,i,y):
    v,_=native.mesh(b.old[i]); p,q=v.reshape(2,24,3).mean(1)
    return p+(q-p)*((y-p[1])/(q[1]-p[1]))


def mast_cross_braces(b):
    existing=[native.mesh(b.old[i])[0].reshape(2,24,3).mean(1) for i in range(1532,1542)]
    count=[]
    for source in range(171,191):
        v=b.source_points(source)
        tip=[]
        for span,hh in [(v[:,1].min(),1),(v[:,1].max(),-1)]:
            cluster=v[abs(v[:,1]-span)<.165]
            p=cluster.mean(0)
            post=min((leg_at(b,i,p[1]) for i in (1504,1505,1506,1507)),key=lambda q:np.linalg.norm(p-q))
            tip.append(post+np.array([0,-hh*.008,0]))
        p,q=tip
        if np.linalg.norm(q-p)<.3:
            continue
        if min(min(np.linalg.norm(z-tip,axis=1).sum(),np.linalg.norm(z-tip[::-1],axis=1).sum()) for z in existing)<.60:
            continue
        i=b.beam(5,'Mast diagonal flat brace',p,q,.17,.16,source=source,physics=True)
        existing.append(np.array(tip))
        count.append(i)
    b.evidence['mast_cross_braces']=count


def mast_planes(b):
    for source,x,zmin,zmax,y,omit in [
        (90,1.76,1.02,7.21,30.545,(0,)),
        (91,2.06,-7.26,-.45,28.143,(2,)),
    ]:
        grate(b,'Main mast maintenance grating',-x,x,zmin,zmax,y,source)
        closed_rails(b,[(-x,zmin),(x,zmin),(x,zmax),(-x,zmax)],y,source,omit)
        if source==90:
            for side in (-1,1):
                root=leg_at(b,1505 if side==1 else 1506,27.755)
                b.beam(5,'Mast forward platform knee',root,[side*1.54,y-.063,6.62],.13,.18,
                       color=DETAIL,source=source,physics=True)
        else:
            for side in (-1,1):
                root=leg_at(b,1504 if side==1 else 1507,21.1)
                b.beam(5,'Mast aft platform knee',root,[side*1.94,y-.066,-5.94],.19,.21,
                       color=DETAIL,source=170 if side<0 else 191,physics=True)
        for side in (-1,1):
            b.beam(5,'Mast platform side runner',[side*x,y-.095,zmin],[side*x,y-.095,zmax],.085,.14,
                   color=DETAIL,source=source,physics=True)

    for source,width,z0,z1,y in [(42,4.638,-.778,5.161,34.088),(31,3.970,-3.509,5.168,36.834)]:
        d=(z1-z0)*.22
        w=.72*width-.10; t=width-.105
        outline=[(-w,z0+.105),(w,z0+.105),(t,z0+d),(t,z1-d),(w,z1-.105),
                 (-w,z1-.105),(-t,z1-d),(-t,z0+d)]
        closed_rails(b,outline,y,source,omit=(0,) if source==42 else (2,4))
        if source==31:
            for a,c in [(z0+d,.22),(.93,z1-d)]:
                b.rail('Mast platform railing',[t,y-.012,a],[t,y-.012,c],.83,source)

    center=[0,40.027,.935816]
    r=1.90
    outline=[(r*np.sin(theta),center[2]+r*np.cos(theta)) for theta in np.arange(12)*np.pi/6.]
    closed_rails(b,outline,center[1],77,omit=(5,6))


def mast_sensors(b):
    b.box_at_source(1,727,'Main spherical radome',color='A0A49E',y_bottom=30.545-.028)
    for source in (14,16):
        v=b.source_points(source); lo,hi=v.min(0),v.max(0)
        x,z=(lo+hi)[[0,2]]*.5; width,_,diam=hi-lo
        base_y=36.834-.022
        split=hi[1]-min(diam*.47,(hi[1]-lo[1])*.49)
        b.fit(726,'Mast sensor body',[x,(split+base_y)*.5,z],[width,split-base_y,diam],
              color=SIGNAL,source=source,physics=True)
        b.fit(788,'Rounded mast sensor crown',[x,(split+hi[1])*.5-.01,z],[width,hi[1]-split,diam],
              color=SIGNAL,source=source)
        if source==14:
            b.fit(726,'Sensor foot and cable collar',[x,37.00,z],[width*.71,.39,diam*.71],
                  color=DARK,source=source)

    for side,source in [(-1,3),(1,2)]:
        points=np.array([[side*.97,26.945,.51],[side*.97,31.40,.51],[side*.977,34.18,-2.53]])
        for p,q in zip(points,points[1:]):
            b.beam(1148,'Twin mast exhaust tube',p,q,.83,.83,color='687375',source=source,physics=True)
        b.fit(727,'Exhaust change of direction',points[1],[.83,.83,.83],color='687375',source=source)
        top=points[-1]; vec=unit(top-points[-2]);
        b.beam(1148,'Exhaust lip',top-vec*.16,top+vec*.16,.91,.91,color='424D51',source=source)
        for y in (28.40,30.34):
            b.beam(5,'Exhaust wall clip',[0,y,.51],[side*.98,y,.51],.105,.115,source=source)

    for source in (84,85):
        b.box_at_source(source,5,'Mast signal yardarm',color='798484')
    for side in (-1,1):
        for i in range(4):
            p=[side*(8.9-i*1.33),39.38,.34]
            q=[side*(4.44-i*.18),23.67,15.72-i*.13]
            b.beam(1148,'Signal rigging to bridge roof',p,q,.016,.016,color='515A5E',source=61 if side>0 else 106)
            p=[side*(8.91-i*1.22),33.57,2.17]
            q=[side*(8.82-i*.77),18.18,.1+i*.44]
            b.beam(1148,'Signal rigging to mast wing',p,q,.016,.016,color='515A5E',source=202 if side>0 else 207)
        for source,z,x,rise in [(113,14.22,5.435,8.2),(111,-14.13,6.78,8.22)]:
            y=23.6844 if source==113 else 20.83
            x0=4.48 if source==113 else 5.875
            nx0,nx1=sorted([side*x0,side*(x+.23)])
            grate(b,'Side antenna service shelf',nx0,nx1,z-.34,z+.34,y,source)
            b.beam(5,'Antenna bracket',[side*x0,y-.37,z],[side*(x+.12),y-.04,z],.095,.16,source=source)
            b.fit(726,'Whip antenna socket',[side*x,y+.095,z],[.19,.21,.19],color=DARK,source=source)
            b.fit(1241,'Stock whip antenna',[side*x,y+rise*.5,z],[.235,rise,.235],color=SIGNAL,source=source)


def mast(b):
    mast_cross_braces(b)
    mast_planes(b)
    mast_sensors(b)


def stairs(b):
    records=[]

    def inclined(lo,hi,width,source,small=False):
        lo,hi=np.array(lo),np.array(hi)
        delta=lo-hi; delta[1]=0
        frame=frame_toward(delta)
        k=1245 if small else 318
        local_bottom=np.array([0.,0.,.195 if small else 0.])
        local_top=np.array([0.,1.,-.36]) if small else np.array([0.,3.,-2.])
        scale=[width/(b.hi[k][0]-b.lo[k][0]),(hi[1]-lo[1])/(local_top[1]-local_bottom[1]),
               np.linalg.norm(delta)/(local_bottom[2]-local_top[2])]
        anchor=lo-frame@(local_bottom*scale)
        i=b.stock_part(k,'Stock inclined staircase',anchor,scale,frame,color=DETAIL,source=source)
        records.append(dict(id=i,kind='inclined',source=source,low=lo.tolist(),top=hi.tolist(),
                            local_low=local_bottom.tolist(),local_top=local_top.tolist()))

    for side in (-1,1):
        key=108 if side==1 else 109
        y=23.6844
        lo,hi=sorted([side*4.46,side*5.23])
        grate(b,'Bridge stair top landing',lo,hi,10.06,11.33,y,key)
        b.rail('Bridge stair landing rail',[side*5.20,y-.013,10.11],[side*5.20,y-.013,10.85],.84,key)
        inclined([side*4.865,22.095,13.59],[side*4.865,y-.004,10.96],.68,key)
        inclined([side*5.64,20.949,12.73],[side*5.64,22.099,13.52],.64,key,small=True)
        b.beam(5,'Bridge landing support',[side*4.50,y-.49,10.31],[side*5.17,y-.06,10.31],.11,.13,
               color=DETAIL,source=key)

    # The supporting wall of this landing runs athwartships in the source.
    # Span to its lip with a short grating at the saved roof elevation.
    y=20.9595
    grate(b,'Aft stair upper landing',1.77,3.07,-12.99,-12.125,y,110)
    inclined([-.31,18.179,-12.47],[1.94,y-.004,-12.47],.66,110)
    b.rail('Aft stair landing rail',[2.03,y-.013,-12.16],[3.04,y-.013,-12.16],.83,110)

    for j,(source,x,z,low,high,outward) in enumerate([
        (122,-5.921,-1.95,9.36,15.833,[-1,0,0]),(123,5.921,-1.95,9.36,15.833,[1,0,0]),
        (31,3.947,.575,34.080,36.834,[1,0,0]),(77,.0,-1.073,36.825,40.027,[0,0,-1]),
    ]):
        frame=frame_toward(outward)
        code=858 if j<2 else 796
        span=b.hi[code]-b.lo[code]
        scale=[(.72 if j<2 else .48)/span[0],(high-low)/span[1],(.38 if j<2 else .20)/span[2]]
        pos=np.array([x,low,z])-frame@np.array([0,b.lo[code][1]*scale[1],0])
        key=b.stock_part(code,'Stock fixed ladder',pos,scale,frame,color=GRATE,source=source)
        records.append(dict(id=key,kind='fixed',source=source,low=low,top=high))
        if j>=2:
            foot=np.array([x,high-.13,z]); behind=foot-np.array(outward)*.22
            b.beam(5,'Mast ladder landing bracket',behind,foot,.41,.13,source=source)

    # Angled supports beneath the wing are much narrower than the stairs.
    for source in (152,153,154,155):
        v=b.source_points(source); side=np.sign(v[:,0].mean()); z=v[:,2].mean()
        b.beam(5,'Mast wing deck knee',[side*5.86,15.865,z],[side*7.68,17.793,z],.20,.21,
               color=DETAIL,source=source,physics=True)

    for side in (-1,1):
        nx0,nx1=sorted([side*5.85,side*6.43])
        grate(b,'Deckhouse ladder landing',nx0,nx1,-2.50,-1.38,15.832,122 if side<0 else 123)
        b.rail('Deckhouse landing side guard',[side*6.41,15.819,-2.47],[side*6.41,15.819,-2.12],.73,122 if side<0 else 123)
    b.evidence['stairs']=records


def fittings(b):
    for i in range(1891,1907,2):
        part=b.old[i]
        x,y,z=xml_xyz(part.find('position'))
        side=np.sign(x)
        frame=frame_toward([side,0,0]);
        b.remove((i,i+1),'Replace flat door and separate handle with one native detailed door')
        b.fit(1652,'Stock deckhouse watertight door',[side*5.980,y,z],[.866,1.72,.112],frame,
              color='626D70',source=0)
    decks=Decks([native.mesh(b.old[i])[0][native.F[8:10]] for i in ids(b.groups['Raised deck'])
                 if b.old[i].get('id')=='701'])
    for side in (-1,1):
        frame=frame_toward([side,0,0])
        for x,y,z in [(5.977,12.13,6.78),(5.977,12.10,15.95),(11.514,11.2,-25.30)]:
            b.fit(1270,'Mounted lifebuoy',[side*x,y,z],[.68,.69,.132],frame,color='9E6148',source=0)
    for source,x,z in [(27,6.18,.475),(28,6.18,.154),(29,6.18,-.163),(30,6.18,-.48)]:
        y=float(decks.y(x,z))
        assert np.isfinite(y)
        b.fit(1252,'Deckhouse mushroom vent',[x,y+.75,z],[.25,1.53,.23],color='858C89',source=source)
    for source in (52,53):
        v=b.source_points(source); center=(v.min(0)+v.max(0))*.5
        x,_,z=center; side=np.sign(x)
        # Narrow bridge-wing supports for the compact director-platform fittings.
        b.beam(5,'Bridge wing equipment shelf',[side*6.42,21.0,z],[x,21.0,z],.22,.20,
               source=source,physics=True)
    for source in (121,126):
        v=b.source_points(source); x,_,z=(v.min(0)+v.max(0))*.5; side=np.sign(x)
        # A compact searchlight on the existing bridge wing, just inboard of the original pad.
        b.fit(1200,'Bridge wing searchlight',[side*6.14,22.10+.31,z],[.45,.62,.36],
              frame_toward([side*.38,0,.925]),color='737C7D',source=source)
