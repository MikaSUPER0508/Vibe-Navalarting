from collections import defaultdict
from functools import partial

from build_v35 import DECK, DARK, EDGE, LIGHT, STEEL, UPPER, basis, compass, yaw
from survey_v35 import ids, native, np
from layout import unit
from sculpt import Decks


def ref(obj,i):
    return [obj,i]


def deck_point(b,x,z):
    y=float(b.deck.y(x,z))
    assert np.isfinite(y),(x,z)
    return np.array([x,y,z])


def actual_side(b,x,z,margin):
    width=float(b.deck.edge(z)[0])
    return np.sign(x)*min(abs(x),width-margin)


def flight_deck(b):
    for i in range(len(b.opaque[50])):
        c,s=b.dimensions(50,i)
        p=deck_point(b,c[0],c[2]); diameter=float(max(s[0],s[2])*.83)
        b.foot(718,'Flight deck tie-down ring',p,[diameter,.023,diameter],color='485052',source=ref(50,i),inset=.009)
    for i in (0,1,2,3,4,5,6,7,8,9,12,14,15):
        c,s=b.dimensions(53,i)
        p=deck_point(b,c[0],c[2]); w=float(max(s[0],s[2]))
        if i in (8,9,12,14,15):
            # Centerline lights clear the already laid painted stripe.
            p[1]+=.014
        color='B8C8AC' if i<8 else 'D0BA83'
        b.foot(726,'Recessed flight deck light lens',p,[w,.032,w],color=color,source=ref(53,i),inset=.013)
    # Housing on the aft face of the step. The three hangar lights already exist.
    for i in (10,11,13):
        c,s=b.dimensions(53,i)
        z=-60.322
        b.beam(726,'Flight deck step approach light',[c[0],c[1],z+.022],[c[0],c[1],z-.075],
               .187,.187,color='B5BD95',source=ref(53,i))


def mooring(b):
    b.fairleads=[]
    for i in range(16,42):
        c,s=b.dimensions(7,i)
        z=float(c[2]);x=actual_side(b,c[0],z,.28)
        p=deck_point(b,x,z); d=float(s[2]); w=min(.36,float(s[0]+.07))
        wider=abs(float(b.deck.edge(z-.18)[0])-float(b.deck.edge(z+.18)[0]))/.36
        f=compass([-np.sign(x)*wider,0,1])@yaw(90)
        b.foot(538,'Mooring fairlead',p,[d,max(.24,float(s[1])*.59),w],f,source=ref(7,i),color='596365')
        b.fairleads.append((np.sign(x),z,d))
    for i in range(104,138):
        c,s=b.dimensions(7,i);p=deck_point(b,actual_side(b,c[0],c[2],.42),c[2])
        code=1239
        b.foot(code,'Mooring bollard',p,[float(s[0]),.39,float(s[2])],source=ref(7,i),color='555E60')
    for i in range(413,430):
        c,s=b.dimensions(7,i);p=deck_point(b,actual_side(b,c[0],c[2],.60),c[2])
        b.foot(5,'Bollard bed plate',p,[s[0],.067,float(s[2])],source=ref(7,i),color='626C6D',inset=.018)
    for i in (12,13,14,15):
        c,s=b.dimensions(7,i); p=deck_point(b,c[0],c[2]);
        b.foot(1040,'Mooring winch mounting pad',p,[s[0]+.14,.12,s[2]+.05],source=ref(7,i),color=EDGE)
        b.foot(539,'Capstan and chain winch',p+[0,.088,0],[s[0],max(.62,s[1]),s[2]],yaw(90),source=ref(7,i),color=DARK)
    for i in (166,167,411,412):
        c,s=b.dimensions(7,i);p=deck_point(b,c[0],c[2]);
        b.foot(538,'Anchor-chain guide fitting',p,[max(s[0],s[2]),.36,min(s[0],s[2])],
               yaw(90 if s[2]>s[0] else 0),color=DARK,source=ref(7,i))
    for i in (68,70):
        v=b.cloud(7,i)
        ends=[]
        for z,u in [(v[:,2].min(),1),(v[:,2].max(),-1)]:
            w=v[abs(v[:,2]-z)<1.30]
            ends.append([float(w[:,0].mean()),float(z+u*.39)])
        low,high=np.asarray(ends)
        distance=np.linalg.norm(high-low)
        count=int(np.ceil(distance/1.20))
        xz=np.linspace(low,high,count+1)
        for j,(a,q) in enumerate(zip(xz,xz[1:])):
            start=deck_point(b,*a)+[0,.095,0];end=deck_point(b,*q)+[0,.095,0]
            z=unit(end-start); x=unit(np.cross([0,1,0],z))
            frame=np.column_stack((x,np.cross(z,x),z))
            b.fit(228,'Foredeck anchor chain link',(start+end)*.5,[.245,.184,np.linalg.norm(end-start)+.065],frame,
                  color='3A4244',group=DECK,source=ref(7,i))
    # Two chain guides immediately below the bow roller and the exposed port anchor.
    for i in (253,254):
        c,_=b.dimensions(7,i);p=deck_point(b,np.sign(c[0])*.25,c[2]-.52)
        b.foot(538,'Bow chain exit guide',p,[.80,.39,.31],yaw(90),source=ref(7,i),color=DARK)


def boats(b):
    for i in range(4):
        c,s=b.dimensions(6,i)
        code=436 if c[0]>0 else 415
        side=np.sign(c[0]); lower=i in (0,3)
        # The original has two matched boats per side, aligned to the davit rails.
        boat=b.fit(code,'Boat in original davit position',c,s*.988,color='868A83',source=ref(6,i))
        foot=c[1]-.5*s[1]
        for z in (c[2]-2.97,c[2]+2.97):
            if lower:
                p=deck_point(b,c[0],z)
                height=max(.23,foot-p[1]+.32)
                b.foot(1422,'Boat cradle on deck',p,[s[0]*.86,height,.30],color=EDGE,source=ref(6,i))
            else:
                p=np.array([side*8.66,17.102,z]); q=np.array([c[0],foot+s[1]*.66,z]);
                b.beam(1148,'Davit suspension on top boat',p,q,.055,.055,color=EDGE,source=ref(6,i))
                for direction in (-1,1):
                    r=q+[direction*s[0]*.40,-s[1]*.32,0]
                    b.beam(1148,'Boat lifting sling',q,r,.047,.047,color=DARK,source=ref(6,i))
        b.details['boats'].append(dict(id=boat,source=ref(6,i)))
    b.evidence['manual_hangar_roof_zone']=dict(x_abs_min=9.6,y_min=15.81,z_min=-17.12,z_max=-9.05,
                                              excluded_source_components=[48,49,50,51,52,53,60,61,62,63,64,65,183,184])


DETAIL_COLOR='6B7677'


def deck_fittings(b):
    for i in (148,149,150,151):
        c,s=b.dimensions(7,i);p=deck_point(b,c[0],c[2])
        b.foot(315,'Deck access cover',p,[s[0],.105,s[2]],color=EDGE,source=ref(7,i))
    for i in (164,165):
        c,s=b.dimensions(7,i);p=deck_point(b,c[0],c[2])
        b.foot(1257,'Side deck service pedestal',p,s,source=ref(7,i),color=DARK)
    for i in (201,202,203,204):
        c,s=b.dimensions(7,i)
        b.foot(5,'Upper deck service rack',[c[0],18.1865,c[2]],s,source=ref(7,i),group=UPPER,color=EDGE)
    for i in (2,3):
        c,s=b.dimensions(7,i)
        b.foot(1200,'Hangar roof corner floodlight',[c[0],15.8332,-35.15],s,yaw(180),color=STEEL,
               group=UPPER,source=ref(7,i))
    for i in (208,209):
        c,s=b.dimensions(7,i)
        b.foot(1200,'Wheelhouse roof signal light',[c[0],23.6844,c[2]],s,yaw(0),color=STEEL,group=UPPER,source=ref(7,i))
    for i in (154,157):
        c,s=b.dimensions(7,i); p=deck_point(b,c[0],c[2]);
        b.foot(1247,'Launcher walkway service locker',p,[max(s[0],.55),s[1]*.81,s[2]],
               color=EDGE,source=ref(7,i))


def side_face(b,side,y,z):
    where=[side*16.,y,z]
    distances=native.ray_hits(where,[-side,0,0],b.wall_mesh)
    if not len(distances):
        return np.nan
    return side*(16-distances[0])


def wall_fit(b,key,label,side,y,z,width,height,depth,color,source,tilt='upright',bed=0):
    x=side_face(b,side,y,z)
    assert np.isfinite(x),(label,side,y,z)
    n=np.array([side,0.,0.])
    f=basis(n)
    mid=np.array([x,y,z])+n*(.5*depth+bed-.018)
    size=[width,height,depth]
    if tilt=='flat':
        f=f[:,[0,2,1]]*np.array([1,1,-1]);size=[width,depth,height]
    result=b.fit(key,label,mid,size,f,group=UPPER,color=color,source=source)
    b.details['wall'].append(dict(id=result,point=[float(x),y,z],normal=n.tolist(),source=source))
    return result


GRILLES=(
    (19.17,11.69,.75,1.45),(17.53,11.27,1.13,.65),(14.28,11.28,1.12,.79),
    (16.87,-5.47,1.33,1.24),(16.87,-7.14,1.33,1.24),
    (14.00,-12.74,2.31,1.98),(11.52,-12.74,2.31,1.98),
    (14.17,-18.05,1.42,1.30),
)


def topside_fittings(b):
    b.wall_mesh=np.concatenate([b.mesh[i] for i in range(1464,1496) if i in b.mesh])
    for side in (-1,1):
        for y,z,w,h in GRILLES:
            source=[2,'UV grille',z,y]
            wall_fit(b,5,'Recessed ventilation grille backing',side,y,z,w,h,.062,'343D40',source)
            wall_fit(b,54,'Stock louver grille',side,y,z,w,h,.10,'7A8585',source,tilt='flat',bed=.045)
        for y,z,w,h in [(22.11,7.56,.87,1.63),(10.30,-9.08,.78,1.56),(21.54,15.27,.79,1.11),
                         (16.91,-13.70,.83,1.55)]:
            wall_fit(b,1652,'UV-located watertight access door',side,y,z,w,h,.132,'677273',[2,'UV door',z,y])
        for y,z in [(11.24,17.24),(9.48,-5.47)]:
            wall_fit(b,5,'UV equipment control box',side,y,z,.23,.29,.19,'636E70',[2,'UV service box',z,y])
        for nodes in (
            [(10.04,-1.64),(13.78,-1.64),(14.55,-.85),(14.55,2.55),(15.55,3.34)],
            [(16.70,-14.36),(18.56,-14.36),(19.36,-14.88),(20.16,-14.88)],
        ):
            path=[]
            for y,z in nodes:
                x=side_face(b,side,y,z)
                if not np.isfinite(x):
                    continue
                path.append(np.array([x+side*.064,y,z]))
            for a,q in zip(path,path[1:]):
                if abs(a[0]-q[0])<.40:
                    b.beam(1148,'UV-located wall service conduit',a,q,.095,.095,color=DETAIL_COLOR,
                           source=[2,'UV service conduit',nodes])


def split_sections(a,c,gaps):
    runs=[]
    for lo,hi in sorted(gaps):
        if hi<=a or lo>=c:
            continue
        if lo-a>.37:
            runs.append((a,lo))
        a=max(hi,a)
    if c-a>.37:
        runs.append((a,c))
    return runs


def edge_pos(b,z,side,y=None,offset=.39,surface=None):
    surface=b.deck if surface is None else surface
    w=float(surface.edge(z)[0])-offset
    x=side*w
    return np.array([x,float(surface.y(x,z)) if y is None else y,z])


def rail_piece(b,a,c,height,source,group=DECK):
    vec=c-a; dist=np.linalg.norm(vec)
    z=unit(vec); x=unit(np.cross([0,1,0],z)); f=np.column_stack((x,np.cross(z,x),z))
    if dist<1.25: key,span=1285,1
    elif dist<2.8:key,span=1286,2
    elif dist<4.0:key,span=1287,3
    elif dist<5.9:key,span=1288,5
    else:key,span=1290,6
    p=(a+c)*.5-[0,.026,0]
    i=b.stock_part(key,'Modern deck-edge railing',p,[1,height,dist/span],f,color='7B8585',group=group,source=source)
    b.details['rails'].append(dict(id=i,a=a.tolist(),c=c.tolist(),fixed_y=(group==UPPER),source=source))


def rails(b):
    flight=Decks([native.mesh(b.old[i])[0][native.F[8:10]] for i in ids(b.groups['Flight deck'])])
    runs=[(-105.28,-61.03,None,.94,8.40),(-57.12,-36.13,None,.73,7.8),
          (-35.16,-10.05,15.8332,.94,8.2),(-7.80,33.46,None,.94,8.35),
          (34.01,54.93,None,.94,8.35),(55.30,65.98,None,.96,7.90)]
    for side in (-1,1):
        gaps=[(z-.65-len*.36,z+.65+len*.36) for sign,z,len in b.fairleads if sign==side]
        gaps.extend([(-17.12,-9.05),(15.32,18.62),(26.2,27.19),(4.20,5.12)])
        for a,c,h,height,max_span in runs:
            for lo,hi in split_sections(a,c,gaps):
                for za,zc in zip((z:=np.linspace(lo,hi,max(2,int(np.ceil((hi-lo)/max_span))+1))),z[1:]):
                    p,q=edge_pos(b,za,side,h),edge_pos(b,zc,side,h)
                    rail_piece(b,p,q,height,[5,'exposed deck perimeter'],UPPER if h is not None else DECK)
        # Follow the narrower actual aft corners before the flight deck meets its full beam.
        path=[edge_pos(b,z,side,offset=.42,surface=flight) for z in (-59.78,-57.12)]
        rail_piece(b,*path,.73,[5,'flight deck aft corner'])
        for z,surface,stop,height in [(-59.78,flight,7.8,.74),(-105.15,None,6.85,.91)]:
            p=edge_pos(b,z,side,offset=.42,surface=surface)
            q=np.array([side*stop,p[1],z])
            rail_piece(b,p,q,height,[5,'open aft deck step'])


def extras(b):
    options=[]

    def pack_one(fun,*args,**kwargs):
        options.append((1,partial(fun,*args,**kwargs)))

    def stock_pair(code,label,y,z,w,h,depth,color,source):
        def add():
            for side in (-1,1):
                wall_fit(b,code,label,side,y,z,w,h,depth,color,source)
        options.append((2,add))

    # Additional access and lighting details drawn from the visible mesh or UV.
    for y,z,w,h in [(12.4,-4.94,.56,.67),(12.55,.08,.72,.52),(12.21,18.64,.54,.61),
                     (23.16,6.51,.26,.29),(22.62,15.03,.25,.36),(17.88,-12.42,.28,.55),
                     (10.05,-7.08,.23,.36),(11.39,-9.67,.26,.36)]:
        stock_pair(5,'UV service box with lip',y,z,w,h,.14,'667477',[2,'UV casing',z,y])
    for i in (287,288,289,290,293,294,295):
        c,s=b.dimensions(7,i)
        z=float(c[2]);x=float(c[0]);
        if z<-58:
            p=deck_point(b,x,z)
            pack_one(b.foot,315,'Additional deck access hatch',p,[s[0],.12,s[2]],color=EDGE,source=ref(7,i))
    for i in (155,156,207):
        c,s=b.dimensions(7,i)
        pack_one(b.fit,726,'Mast aft platform axial housing',c,s,color=DETAIL_COLOR,source=ref(7,i))
    for i in (96,98,99):
        c,s=b.dimensions(7,i)
        # The front ledge was brought to the saved face when the bridge was rebuilt.
        c[2]=21.397
        pack_one(b.fit,5,'Bridge fascia mounting box',c,s,color=DETAIL_COLOR,source=ref(7,i))
    for i in (425,426):
        c,s=b.dimensions(7,i)
        p=deck_point(b,c[0]+.67,c[2])
        pack_one(b.foot,1101,'Mooring small lead',p,[.40,.23,.36],color=DARK,source=ref(7,i))
    return options
