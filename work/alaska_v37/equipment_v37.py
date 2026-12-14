from functools import partial

from survey_v37 import native, np, points, world, xml_xyz
from build_v35 import DECK, UPPER, STEEL, basis, yaw
from layout import unit
from walls_v37 import panel, wall_anchor


DARK='4C585B'
TRIM='677476'
LIGHT='889392'


def lockers(b):
    for i in (287,288,289,290,293):
        c,s=b.dimensions(7,i);x,_,z=c
        y=18.1865
        turn=180 if i in (287,288,293) else 0
        size=[s[0]*.98,s[1]*.995,min(s[2],.973)]
        shelf=b.fit(5,'Equipment locker plinth',[x,y+.025,z],[size[0]+.056,.076,size[2]+.075],
                    color=DARK,source=[7,i])
        b.foot(1248,'Four-square deckhouse equipment locker' if i<293 else 'Deckhouse end equipment locker',
               [x,y+.055,z],size,yaw(turn),group=UPPER,color='727E7D',source=[7,i])
    b.evidence['officer_deck_lockers']=[287,288,289,290]


def fixed(b,low,high,frame,width,depth,code,label,source,anchors=()):
    low=np.asarray(low);scale=np.array([width,high-low[1],depth])/(b.hi[code]-b.lo[code])
    at=low-frame@(np.array([0,b.lo[code][1],b.lo[code][2]])*scale)
    i=b.stock_part(code,label,at,scale,frame,color=TRIM,source=source)
    b.details['ladders'].append(dict(id=i,low=float(low[1]),high=high,source=source))
    for y in anchors:
        f=low.copy();f[1]=y
        b.fit(5,'Fixed ladder steel wall shoe',f+frame[:,2]*.055,[width+.08,.13,.22],frame,
              color=STEEL,source=source)
    return i


def ladders(b):
    # The near-vertical access runs have rung marks in the original opaque UV.
    # Their departures and exits use the saved decks beside those marks.
    for side in (-1,1):
        n=np.array([side,0,0]);f=basis(n)
        x=side*5.926;z=20.07
        y=float(b.deck.y(side*6.13,z))
        if y<9.5:
            y=9.84
            ground=float(b.deck.y(side*6.13,z))
            b.fit(345,'Deckhouse ladder intermediate foot platform',[side*6.24,y-.046,z],[.70,.09,.78],
                  color=TRIM,source=[2,'forward UV rung strip'])
            for dz in (-.30,.30):
                b.beam(5,'Ladder platform diagonal support',[side*5.885,ground+.25,z+dz],
                       [side*6.56,y-.073,z+dz],.109,.125,color=STEEL,source=[2,'forward UV rung strip'])
            fixed(b,[side*6.45,ground-.011,z],y,basis(n),.41,.18,793,'Lower deckhouse fixed approach ladder',
                  [2,'forward UV rung strip'])
        fixed(b,[x,y-.011,z],15.8332,f,.53,.22,858,'Forward deckhouse external ladder',
              [2,'forward UV rung strip'],(y+.23,y+2.53,15.56))

        f=basis([0,0,1]);z=-12.861
        fixed(b,[side*4.81,18.1765,z-.006],20.9595,f,.50,.21,796,'Aft deckhouse access ladder',
              [2,'aft wall rung strip'],(18.56,20.73))

        f=basis([0,0,-1]);z=4.150
        fixed(b,[side*3.19,20.950,z],23.6844,f,.51,.216,796,'Wheelhouse aft access ladder',
              [2,'aft bridge landing'],(21.20,23.41))
        # Save the wing stair route where the OBJ geometry actually lands at
        # the rail gap. The handrail members remain separate native parts.
        x=side*5.83
        b.rail('Lower wing stair entry handhold',[x,20.94,12.42],[x,20.95,12.93],.78,[2,108 if side>0 else 109])
        b.rail('Platform ladder top handhold',[side*4.43,20.946,-12.79],[side*4.04,20.946,-12.79],.77,
               [2,'aft wall rung strip'])


def aerials(b):
    # Radial radio antenna from the supplied detail image, seated in the clear
    # aft part of the saved bridge roof.
    x,z=-2.79,6.24;y=23.6844
    b.foot(726,'Radial antenna base flange',[x,y,z],[.72,.165,.72],group=UPPER,color=DARK,source=['photo',4])
    b.foot(726,'Radial antenna pole lower socket',[x,y+.110,z],[.36,.42,.36],group=UPPER,color=TRIM,source=['photo',4])
    b.foot(1148,'Radial antenna lower pole',[x,y+.36,z],[.228,1.91,.228],group=UPPER,color=STEEL,source=['photo',4])
    for yy in (y+.58,y+1.18,y+2.04):
        b.fit(726,'Radial antenna pole mounting band',[x,yy,z],[.286,.081,.286],color=LIGHT,source=['photo',4])
    b.fit(1147,'Radial antenna tapered top post',[x,y+2.60,z],[.216,.87,.216],color=STEEL,source=['photo',4])
    hub=np.array([x,y+3.055,z])
    b.fit(726,'Radial antenna hub',hub,[.188,.165,.188],color=TRIM,source=['photo',4])
    frame=np.array([[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]])
    for j,angle in enumerate(np.linspace(0,2*np.pi,10,endpoint=False)+.142):
        v=np.array([np.cos(angle),0.,np.sin(angle)])
        radius=1.69 if j%2==0 else 1.37
        tip=hub+v*radius+[0,-.085,0]
        b.beam(1148,'Radial antenna metallic whip',hub,tip,.032,.036,color=LIGHT,source=['photo',4])
        b.beam(726,'Radial antenna root isolator',hub+v*.08,hub+v*.22,.069,.069,color=DARK,source=['photo',4])
    for sx,sz in ((.26,.18),(-.26,.18),(.26,-.18),(-.26,-.18)):
        b.fit(726,'Antenna foundation bolt',[x+sx,y+.145,z+sz],[.052,.034,.052],frame,
              color=LIGHT,source=['photo',4])
    b.evidence['photo_antenna']=dict(base=[x,y,z],tip_y=float(hub[1]),radiators=10)


def poles(b):
    for key in range(178,183):
        v=b.cloud(7,key);a,c=v.min(0),v.max(0)
        low=(a+c)/2
        limbs=[]
        for ratio in (.02,.61,.79,.91,.985):
            wanted=a[1]+ratio*(c[1]-a[1]);near=v[np.argsort(abs(v[:,1]-wanted))[:max(4,len(v)//10)]]
            limbs.append(near.mean(0))
        q=np.array(limbs);dy=float(b.deck.y(q[0,0],q[0,2])-q[0,1]);q[:,1]+=dy
        if not np.isfinite(q).all():
            continue
        b.foot(726,'Side deck curved light pole base',q[0],[.29,.21,.29],color=DARK,source=[7,key])
        q[0,1]+=.08
        for i,(p,c) in enumerate(zip(q,q[1:])):
            if np.linalg.norm(c-p)>.055:
                b.beam(1148,'Side deck curved light pole member',p,c,.093 if i<2 else .073,.092,
                       color=TRIM,source=[7,key])
        b.fit(5,'Side deck weatherlight head',q[-1]+[0,-.037,0],[.194,.085,.178],color=TRIM,source=[7,key])
        b.fit(5,'Side deck weatherlight lens',q[-1]+[0,-.083,0],[.144,.038,.129],color='B0BBB2',source=[7,key])


def wall_services(b):
    for i in (71,72,73,74,77,78,79,80,100,101,102,103):
        c,s=b.dimensions(7,i);x,y,z=c;side=np.sign(x)
        hosts=(1481,) if y>11.66 else tuple(range(1474,1482))
        try:
            base,n,host,_=wall_anchor(b,c,hosts,np.array([side,0,0]))
        except ValueError:
            continue
        frame=basis(n);mount=base+n*.122
        k=b.beam(726,'Stock cylindrical wall service fitting',mount+[0,-.5*s[1],-.035],mount+[0,.5*s[1],.035],
                 .17,.167,color=LIGHT,source=[7,i])
        for sign in (-1,1):
            p=base+np.array([0.,sign*(s[1]*.29),0.])
            b.beam(5,'Service fitting wall clip',p-n*.012,p+n*.142,.10,.10,color=TRIM,source=[7,i])
        b.fit(5,'Wall service actuator enclosure',base+n*.054+[0,-.26,0],[.18,.165,.143],frame,
              color=DARK,source=[7,i])

    for side in (-1,1):
        for j,y,z in [(1,10.54,-5.14),(2,11.22,-6.49),(3,11.86,-6.48)]:
            center=[side*4.89,y,z]
            try:
                panel(b,5,'Deckhouse recessed exchange box',center,[.318,.49,.09],(1475,1481),[side,0,0],TRIM,
                      [7,138+j if side>0 else 141+j])
            except ValueError:
                continue


def deck_fittings(b):
    poles(b)
    wall_services(b)
    # Existing davit masts and the user's overhead runner are preserved. These
    # four side ties follow the lower brackets present in the opaque hull OBJ.
    for i in (38,39,40,41):
        q=b.cloud(2,i);c,s=b.dimensions(2,i);side=np.sign(c[0]);z=c[2]
        a=q[np.argsort(q[:,1])[:4]].mean(0);h=q[np.argsort(q[:,1])[-4:]].mean(0)
        for gap in (-.109,.109):
            b.beam(5,'Davit lower reach reinforcement',[h[0],h[1]-.08,z+gap],
                   [a[0],a[1]+.10,z+gap],.093,.117,color=STEEL,source=[2,i])
        b.fit(5,'Davit trunk wall shoe',[side*5.966,c[1]+.26,z],[.13,s[1]*.62,.44],color=TRIM,source=[2,i])

    for side in (-1,1):
        y=23.6844-.020
        for a,c in [(4.25,7.15),(7.15,9.91),(11.57,13.72),(14.68,16.18),(16.18,17.18)]:
            b.rail('Wheelhouse roof outer walkway railing',[side*4.434,y,a],[side*4.434,y,c],.86,[2,'walkway edge'])
        p=np.array([side*4.434,y,17.18]);q=np.array([side*2.61,y,19.20]);
        b.rail('Wheelhouse chamfered roof railing',p,q,.86,[2,'walkway edge'])
        b.rail('Walkway rail rear return',[side*4.434,y,4.253],[side*3.60,y,4.253],.86,[2,'ladder opening'])
        y=18.1865-.021
        for a,c in [(-12.75,-9.51),(-9.51,-6.45),(-6.45,-3.32)]:
            b.rail('Aft deckhouse shoulder walkway railing',[side*5.837,y,a],[side*5.837,y,c],.90,[2,'deckhouse outer edge'])


def optional_details(b):
    # Each row is a complete, already located item. Symmetric items are added
    # as pairs so the part ceiling never leaves one side half built.
    options=[]
    step=(1324,);n=(0,0,-1);z=-60.099
    for x in (.39,1.87,2.93,3.20,5.21,7.78):
        for y in (7.15,8.71):
            def item(x=x,y=y):
                for side in (-1,1):
                    panel(b,5,'Aft wall inset hinge and conduit box',[side*x,y,z],[.116,.195,.068],step,n,TRIM,
                          [2,'aft wall access detailing'])
            options.append((2,item))
    hull=(1464,1465,1467,1468)
    for z0,y in [(-33.98,12.38),(-31.3,13.53),(-28.42,14.06),(-26.81,14.08),(-24.33,14.09),
                 (-22.90,14.10),(-20.77,12.85),(-19.44,14.0),(-18.27,14.13)]:
        def bracket(z0=z0,y=y):
            for side in (-1,1):
                panel(b,5,'Hangar wall pipe mounting saddle',[side*11.52,y,z0],[.175,.22,.145],hull,[side,0,0],TRIM,
                      [2,'hangar side pipe supports'])
        options.append((2,bracket))
    for x,z0,y in ((2.08,-5.81,18.21),(2.08,-4.51,18.21),(1.91,-9.34,18.21),(2.26,-10.91,18.21),
                   (3.17,-18.31,15.85),(7.64,-27.86,15.85),(2.81,-24.71,15.85)):
        def clip_on(x=x,z0=z0,y=y):
            for side in (-1,1):
                b.fit(726,'Existing equipment and hatch mounting foot',[side*x,y,z0],[.117,.078,.121],
                      color=LIGHT,source=[7,'equipment footing'])
        options.append((2,clip_on))
    # Available one-piece closures at the visibly distinct fore and aft steps.
    for x,y in ((-2.54,7.31),(2.63,8.20),(.44,8.97),(-.51,8.92)):
        options.append((1,partial(panel,b,5,'Aft service connection face block',[x,y,z],
                                  [.117,.132,.072],step,n,TRIM,[2,'aft service photo'])))
    for yy in (10.01,11.03,12.01,13.0,13.92):
        def latch(yy=yy):
            for side in (-1,1):
                b.fit(5,'Hangar shutter frame latch',[side*6.77,yy,-35.444],[.157,.083,.107],
                      color=LIGHT,source=[2,'shutter guide detail'])
        options.append((2,latch))
    for x1,z1,y1 in [(.91,-6.00,19.44),(.92,-4.34,19.44),(1.45,-6.0,19.44),(1.44,-4.33,19.44)]:
        def cover(x=x1,z=z1,y=y1):
            for side in (-1,1):
                b.fit(5,'Equipment locker top lid flange',[side*x,y,z],[.42,.04,.16],color=LIGHT,
                      source=[7,'locker photo'])
        options.append((2,cover))
    return options
