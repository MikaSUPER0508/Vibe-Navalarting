
from survey_v22 import *
from verify_v19 import mesh as cat,local_distance
from validate_v8 import exterior
from deck_overlap import scan
from itertools import combinations

HULL,DECK=Q.S.HULL,Q.S.DECK
M=Q.MIRROR
ZA_BOW=53.
HOLE_A=58.4985
HOLE_B=60.9525
HOLE_INSIDE=1.39

# Existing broad weather-deck panels and the corner strip they absorb.
AFT_MAP=[
 (5.940964,3.5259172,-52.,6.050964,3.522,-52.),
 (5.924585,3.4600025,-52.,6.034585,3.4600025,-52.),
 (5.814146,3.5346217,-55.5,5.924146,3.53088784,-55.5),
 (5.794816,3.4688878,-55.5,5.904816,3.4688878,-55.5),
 (5.814146,3.5106217,-55.5,5.913,3.50688784,-55.5),
 (5.7675,3.5385,-58.4985,5.8155,3.5385,-58.4985),
 (5.7675,3.5145,-58.4985,5.806576,3.5145,-58.4985),
 (5.487,3.558,-64.9965,5.541,3.558,-64.9995),
 (5.487,3.534,-64.9965,5.532,3.532,-64.9995),
 (5.448,3.562,-66.306,5.4885,3.5625,-66.3525),
 (5.448,3.538,-66.306,5.451,3.537,-66.3525),
 (4.098,3.6435,-66.75,4.116,3.6435,-66.807),
 (4.098,3.6195,-66.75,4.03,3.6195,-66.807),
 (2.7315,3.6165,-67.074,2.7435,3.702,-67.128),
 (2.7315,3.5925,-67.074,2.7185,3.678,-67.128),
 (1.839,3.6315,-67.1985,1.839,3.7185,-67.251),
 (1.839,3.6075,-67.1985,1.818,3.6945,-67.251),
]
AFT_PLATES=(3426,3428,11654,11655,11695,11696,11753,11754,11761,11762)
AFT_RIB=(7857,7858,*range(12699,12707),11571,11572,11575,11576,11682,11683)

def stern_deck(s):
    changed=[]
    for i in AFT_PLATES:
        v,_=R.geom(s.parts[i])
        p=v.copy()
        for k,row in enumerate(v):
            sign=np.sign(row[0])
            q=row*[sign,1,1]
            for x,y,z,xx,yy,zz in AFT_MAP:
                if np.linalg.norm(q-[x,y,z])<.00012:
                    p[k]=[sign*xx,yy,zz]
                    break
        if not np.array_equal(p,v):
            Q.shape(s,p,'Deck',i,'Widen the structural deck to the continuous sheer instead of adding edge slivers')
            changed.append(i)
    for i in AFT_RIB:
        if i in s.parts:
            s.remove(i,'The stern edge is now part of the full weather-deck panel')
    return {'spans':changed,'removed':list(AFT_RIB)}

# stations from the approved centerline/deck and the original outer lower hull.
# Z, outer X, deck edge level, hull heel level, new structural perimeter width.
BOW_FRAMES=[
 (53.,4.671575,5.013563,4.898563,.110),
 (55.47,4.217184,5.089899,4.992638,.230),
 (58.4985,3.5055,5.322,5.214,.245),
 (60.9525,2.868,5.5005,5.3925,.220),
 (63.18,2.214,5.6565,5.547,.205),
 (65.001,1.59,5.793,5.664,.190),
 (66.2205,1.116,5.895,5.7375,.170),
 (67.215,.6705,5.9865,5.7975,.145),
 (68.3025,.123,6.07739552,5.868,.090),
 (68.3535,.075,6.08120149,5.871,0.),
 (68.391,.000030,6.084,5.8755,0.),
]
def deck_elevation(surface,x,z):
    p=np.array([[x,z]])
    y=exterior(p,surface,1)[0]
    if np.isfinite(y):
        return y
    for dz in (-.000005,.000005):
        y=exterior(p+np.array([[0.,dz]]),surface,1)[0]
        if np.isfinite(y):
            return y
    raise ValueError(('No approved deck contour',x,z))

def pipe_wing(s,a,b):
    mouth=np.array(L.ARMOR_DOC['ducts']['starboard']['collars'][1]['surface_rim'])
    # The game bore has 24 edges, but the mouth follows the original
    # perimeter. Ignore the intermediate points on its straight edges.
    prev=np.roll(mouth,1,axis=0)
    follow=np.roll(mouth,-1,axis=0)
    offset=np.linalg.norm(np.cross(mouth-prev,follow-prev),axis=1)/np.linalg.norm(follow-prev,axis=1)
    inner=mouth[offset>.00012]
    outer=np.array([[HOLE_INSIDE,a['core_y'],a['z']],[a['inner'],a['iy'],a['z']],
                    [b['inner'],b['iy'],b['z']],[HOLE_INSIDE,b['core_y'],b['z']]])
    center=inner[:,[0,2]].mean(0)
    def phase(p):
        d=p[:,[0,2]]-center
        return np.arctan2(d[:,1],d[:,0])
    start=phase(outer)[0]
    angles=lambda p:np.mod(phase(p)-start,2*np.pi)
    theta=angles(inner)
    order=np.argsort(theta)
    inner=inner[order];theta=theta[order]
    outer_theta=angles(outer)
    n=len(inner)
    # Align the four corners with actual hole vertices. Optimize the layout
    # across the entire ring so there is no extra triangle at a corner.
    matches=[]
    for p in combinations(range(n),4):
        for rotation in range(4):
            chosen=np.asarray(p)[np.r_[rotation:4,0:rotation]]
            error=np.angle(np.exp(1j*(theta[chosen]-outer_theta)))
            matches.append((float(error@error),chosen))
    def valid_quad(q):
        xz=q[:,[0,2]]
        d=np.roll(xz,-1,axis=0)-xz
        next_d=np.roll(d,-1,axis=0)
        cr=d[:,0]*next_d[:,1]-d[:,1]*next_d[:,0]
        return np.all(cr>1.e-9) or np.all(cr<-1.e-9)
    for _,keys in sorted(matches,key=lambda o:o[0]):
        exterior_ring=np.zeros_like(inner)
        for j,(i0,i1) in enumerate(zip(keys,np.roll(keys,-1))):
            count=(i1-i0)%n
            along=(np.arange(count+1)+i0)%n
            tr=np.mod(theta[along]-theta[i0],2*np.pi)
            f=tr/tr[-1]
            exterior_ring[along]=outer[j]+f[:,None]*(outer[(j+1)%4]-outer[j])
        patches=[np.array([exterior_ring[j],exterior_ring[(j+1)%n],
                          inner[(j+1)%n],inner[j]]) for j in range(n)]
        if all(valid_quad(q) for q in patches):
            break
    else:
        raise ValueError('The foredeck mouth cannot be fitted within the four structural corners')
    saved=[]
    for q in patches:
        for sign in (-1,1):
            face=q*[sign,1.,1.]
            saved.extend(Q.plate(s,face,face-[0,.024,0],'Deck',DECK,
                         'Fit an exact four-sided plate to a straight section of the chain-pipe mouth'))
    return saved

def bow_deck(s):
    old=[i for i in gs['Deck'] if mesh[i][0][:,2].min()>=52.9999]
    roofmesh=cat(ps,old)
    roof=roofmesh[:,:,[1,0,2]]
    stops=[]
    for z,x,y,foot,lip in BOW_FRAMES:
        inn=x-lip
        rawz=min(z,68.39099)
        if z>=68.3025:
            cy=iy=y
        else:
            cy=deck_elevation(roof,0.,rawz)
            iy=deck_elevation(roof,inn,rawz)
        if z==53:
            knee=1.86857
        elif z==55.47:
            knee=1.71117
        elif z==HOLE_A:
            knee=1.35
        else:
            knee=0
        ky=deck_elevation(roof,knee,rawz) if knee else cy
        core_y=cy+(iy-cy)*HOLE_INSIDE/inn if z in (HOLE_A,HOLE_B) else None
        stops.append(dict(z=z,outer=x,oy=y,foot=foot,inner=inn,iy=iy,cy=cy,knee=knee,ky=ky,
                          core_y=core_y))
    for i in old:
        s.remove(i,'Replace the fragmented foredeck and edge with one structural deck layout')
    clipped=pipe_wing(s,stops[2],stops[3])
    perimeter=[]
    main=[]
    for j,(a,b) in enumerate(zip(stops,stops[1:])):
        if a['z']>=68.3025:
            main.append(L.section_part(s,
                [[a['outer'],a['foot'],a['z']],[a['outer'],a['oy'],a['z']]],
                [[b['outer'],b['foot'],b['z']],[b['outer'],b['oy'],b['z']]],
                'Deck',HULL,'One solid transverse nose closes the structural perimeter'))
            continue
        def curb(st):
            z=st['z'];inn=st['inner'];iy=st['iy']
            drop=.060 if z<HOLE_A-1.e-6 or z>HOLE_B+1.e-6 else .024
            return np.array([[st['outer'],st['oy'],z],[inn,iy,z],
                             [st['outer'],st['foot'],z],[inn,iy-drop,z]])
        for sign in (-1,1):
            mask=np.array([sign,1.,1.])
            perimeter.append(s.solid(np.r_[curb(b),curb(a)]*mask,'Deck Edges',
                'Build the structural perimeter with the deck on one common roof line',HULL))
            def slab(st,first,second):
                z=st['z']
                pts={'center':(0.,st['cy']),'knee':(st['knee'],st['ky']),'rim':(st['inner'],st['iy']),
                     'pipe':(HOLE_INSIDE,st['core_y'])}
                x,y=pts[first];xx,yy=pts[second]
                drop=.060 if z<HOLE_A-1.e-6 or z>HOLE_B+1.e-6 else .024
                return np.array([[x,y,z],[xx,yy,z],[x,y-drop,z],[xx,yy-drop,z]])
            if j==0:
                interior=[('center','knee'),('knee','rim')]
            elif j==2:
                interior=[('center','pipe')]
            else:
                interior=[('center','rim')]
            for first,second in interior:
                p=np.r_[slab(b,first,second),slab(a,first,second)]*mask
                main.append(s.solid(p,'Deck','Fit a broad main weather-deck panel between structural perimeter connections',DECK))
    return dict(perimeter=perimeter,deck=main,pipe_wings=clipped,
                removed=sorted(old),frames=stops)

